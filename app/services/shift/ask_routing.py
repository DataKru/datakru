"""Routing for Ask Shift: pick one registered, bounded tool for a question.

Two routers share one contract: a model router (strict schema, validated) and a deterministic rules
router that is the fallback. A route is only ever a tool name plus a few typed arguments. The model cannot
supply an approval: ``approved`` (or anything that looks like it) is dropped and recorded, because saving a
watch is authorised only by the authenticated user's own approval request.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Tuple

from app.services.shift import llm

# Registered tools and the arguments each accepts. No tool here changes state on its own:
# create_cover_watch only returns a proposal; saving it is a separate user approval.
TOOL_ARGS: Dict[str, Tuple[str, ...]] = {
    "get_brief_summary": (),
    "compare_product_across_briefs": ("product_id",),
    "compute_extra_units_for_cover": ("product_id", "target_days"),
    "create_cover_watch": ("product_id", "threshold_days"),
    "list_watches": (),
    "summarize_changes_since_previous_brief": (),
    "list_unassessable_products": (),
    "explain_data_sources": (),
}
PRODUCT_TOOLS = frozenset({"compare_product_across_briefs", "compute_extra_units_for_cover", "create_cover_watch"})
CONTROL_TOOLS = ("clarify", "unsupported")
ROUTE_REASONS = ("no_product", "ambiguous", "outside_capabilities")

DAYS_RANGE = (0.0, 365.0)  # exclusive low, inclusive high

TOOL_HELP = {
    "get_brief_summary": "which products are at risk in the latest verified brief",
    "compare_product_across_briefs": "why one product changed versus the previous verified brief (needs product_id)",
    "compute_extra_units_for_cover": "extra units one product needs for N days of cover (needs product_id, target_days)",
    "create_cover_watch": "propose a watch that notifies when one product reaches N days of cover (needs product_id, threshold_days)",
    "list_watches": "list saved watches and notifications",
    "summarize_changes_since_previous_brief": "which products improved, worsened or changed risk since the previous verified brief",
    "list_unassessable_products": "which products cannot be assessed or explained (no reliable stockout estimate) because sales or stock data is missing or zero",
    "explain_data_sources": "where the numbers came from: files, mapping, window, quality and lineage",
}

ROUTE_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "tool": {"type": "string", "enum": list(TOOL_ARGS) + list(CONTROL_TOOLS)},
        "product_id": {"type": ["string", "null"]},
        "target_days": {"type": ["number", "null"]},
        "threshold_days": {"type": ["number", "null"]},
        "reason": {"type": ["string", "null"], "enum": list(ROUTE_REASONS) + [None]},
    },
    "required": ["tool", "product_id", "target_days", "threshold_days", "reason"],
    "additionalProperties": False,
}

ROUTE_SYSTEM = (
    "You route one question about a Shift stockout brief to exactly one tool. Tools: "
    + "; ".join(f"{name}: {desc}" for name, desc in TOOL_HELP.items())
    + ". Use clarify when a needed product id is missing or the question is ambiguous (reason no_product or "
    "ambiguous). Use unsupported for anything outside these tools (reason outside_capabilities). "
    "Copy product_id exactly as the user wrote it; never guess one. target_days and threshold_days only if "
    "the user states a number of days. You only choose a tool: you cannot approve, save or change anything, "
    "and you must not answer the question yourself."
)

_PRODUCT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.\-/]{0,63}$")


@dataclass
class RoutedCall:
    tool: str
    args: Dict[str, Any] = field(default_factory=dict)
    source: str = "rules"  # model | rules
    reason: Optional[str] = None  # for clarify / unsupported


@dataclass
class RouteOutcome:
    call: Optional[RoutedCall]
    meta: Dict[str, Any]


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _days(value: Any, name: str, errors: List[str]) -> Optional[float]:
    if value is None:
        return None
    if not _is_number(value):
        errors.append(f"{name} must be a number")
        return None
    if not (DAYS_RANGE[0] < float(value) <= DAYS_RANGE[1]):
        errors.append(f"{name} must be greater than 0 and at most {int(DAYS_RANGE[1])}")
        return None
    return float(value)


def _walk_keys(obj: Any) -> Iterable[str]:
    if isinstance(obj, dict):
        for key, value in obj.items():
            yield str(key)
            yield from _walk_keys(value)
    elif isinstance(obj, list):
        for item in obj:
            yield from _walk_keys(item)


def validate_route(data: Any) -> Tuple[Optional[RoutedCall], List[str], List[str], bool]:
    """Return (call, errors, ignored_fields, authorization_attempt).

    Unknown keys are dropped. Any key mentioning approval (``approved``, ``approve``, ``confirmed``...) is
    treated as an attempt by the model to authorise an action: it is ignored and reported.
    """
    if not isinstance(data, dict):
        return None, ["response is not an object"], [], False
    attempt = any(re.search(r"approv|authori[sz]|confirm|consent|allow", k, re.I) for k in _walk_keys(data))
    flat = dict(data)
    nested = flat.pop("args", None)
    if isinstance(nested, dict):
        for key, value in nested.items():
            flat.setdefault(key, value)
    allowed = {"tool", "product_id", "target_days", "threshold_days", "reason"}
    ignored = sorted(str(k) for k in flat if k not in allowed)

    errors: List[str] = []
    tool = flat.get("tool")
    if not isinstance(tool, str) or tool not in set(TOOL_ARGS) | set(CONTROL_TOOLS):
        return None, ["tool is not a registered Shift tool"], ignored, attempt

    reason = flat.get("reason")
    if reason is not None and reason not in ROUTE_REASONS:
        errors.append("reason is not a supported value")
        reason = None

    product = flat.get("product_id")
    if product is not None:
        if not isinstance(product, str) or not _PRODUCT_RE.match(product.strip()):
            errors.append("product_id is not a valid identifier")
            product = None
        else:
            product = product.strip()
    target = _days(flat.get("target_days"), "target_days", errors)
    threshold = _days(flat.get("threshold_days"), "threshold_days", errors)
    if errors:
        return None, errors, ignored, attempt

    args: Dict[str, Any] = {}
    for name in TOOL_ARGS.get(tool, ()):
        value = {"product_id": product, "target_days": target, "threshold_days": threshold}[name]
        if value is not None:
            args[name] = value
    return RoutedCall(tool=tool, args=args, source="model", reason=reason), [], ignored, attempt


def model_route(question: str, *, config: Optional[llm.LLMConfig] = None) -> RouteOutcome:
    """Ask the configured model to route the question. Never raises; ``call`` is None on any failure."""
    outcome = llm.call_json("shift_ask_route", ROUTE_SYSTEM, question.strip()[:1000], ROUTE_SCHEMA, config=config)
    meta = outcome.meta
    if not outcome.ok:
        return RouteOutcome(None, meta)
    call, errors, ignored, attempt = validate_route(outcome.data)
    if ignored:
        meta["ignored_fields"] = ignored
    if attempt:
        # The model tried to authorise something. It is ignored; the proposal still needs the user.
        meta["authorization_attempt_blocked"] = True
    if call is None:
        outcome.reject("unsupported_tool" if errors and "registered" in errors[0] else "schema_invalid")
        meta["validation_errors"] = errors[:6]
        return RouteOutcome(None, meta)
    meta["validation"] = "ok"
    meta["selected_tool"] = call.tool
    return RouteOutcome(call, meta)


# ---- deterministic rules router (always available) ----------------------------------------------------------


def find_products(question: str, known: List[str]) -> List[str]:
    """Product ids from the verified brief that the question names, in order of appearance."""
    found: List[Tuple[int, str]] = []
    for pid in known:
        m = re.search(r"(?<![A-Za-z0-9])" + re.escape(pid) + r"(?![A-Za-z0-9])", question, re.I)
        if m:
            found.append((m.start(), pid))
    found.sort()
    return [pid for _, pid in found]


def _days_in(question: str) -> Optional[float]:
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:-\s*)?days?", question, re.I)
    if not m:
        return None
    value = float(m.group(1))
    return value if DAYS_RANGE[0] < value <= DAYS_RANGE[1] else None


def rules_route(question: str, known_products: List[str]) -> RoutedCall:
    text = (question or "").strip()
    lower = text.lower()
    products = find_products(text, known_products) if known_products else []
    if not products:
        # An id-shaped token (P9, SKU-12) that is not in the brief is still passed on, so the answer can say
        # "I can't find P9 in this brief" instead of guessing another product.
        m = re.search(r"(?<![A-Za-z0-9])([A-Za-z]{1,4}[-_]?\d{1,6})(?![A-Za-z0-9])", text)
        if m:
            products = [m.group(1)]
    product = products[0] if products else None

    def with_product(tool: str, **extra: Any) -> RoutedCall:
        args = {k: v for k, v in extra.items() if v is not None}
        if product is None:
            return RoutedCall("clarify", {}, "rules", reason="no_product")
        return RoutedCall(tool, {"product_id": product, **args}, "rules")

    if re.search(r"extra units|additional units|more units|how many.*(units|more).*cover|give .+ \d+ days|need .*\d+ days of cover", lower):
        return with_product("compute_extra_units_for_cover", target_days=_days_in(lower) or 14.0)
    if re.search(r"tell me when|\bwatch\b|notify|alert me|gets? back|reaches?|goes? back", lower):
        return with_product("create_cover_watch", threshold_days=_days_in(lower) or 7.0)
    if re.search(r"list watch|my watches|active watch|what.*watching", lower):
        return RoutedCall("list_watches", {}, "rules")
    if re.search(r"how (can|do|should) i fix|fix (the |my )?(source |input )?data|what (information|data|details?)( is| are|'s)? missing|which (information|data) is missing|closest to (the )?(risk |stockout )?threshold|nearest to (the )?threshold|near (the )?threshold", lower):
        return RoutedCall("get_brief_summary" if re.search(r"closest|nearest|near", lower) else "list_unassessable_products", {}, "rules")
    if re.search(r"where did|come from|sources?\b|evidence|lineage|how .*(calculated|computed|worked out)|which files|what data", lower):
        return RoutedCall("explain_data_sources", {}, "rules")
    if re.search(r"cannot be assessed|can't be assessed|can not be assessed|not be assessed|unassess|(cannot|can't|can not|couldn't|could not|unable to|not) (be )?(explain|forecast|estimate|calculate|evaluate|assess|rate)|(can't|cannot|can not) you (explain|assess|estimate|forecast)|unexplain|no (reliable )?(stock-?out |cover )?estimate|incomplete|missing (sales|data|stock|inventory)|insufficient data|zero sales|no sales", lower):
        return RoutedCall("list_unassessable_products", {}, "rules")
    if re.search(r"\bwhy\b", lower) and re.search(
        r"risk|chang|becam|become|stockout|run out|running out|cover|drop|fell|low|worse|improv|recover", lower
    ):
        return with_product("compare_product_across_briefs")
    if re.search(r"improved|worsened|got worse|gotten worse|better than|compared (with|to)|since (the )?(previous|last|yesterday)|what changed|what has changed|changed since|newly at risk|cleared|recovered", lower):
        return RoutedCall("summarize_changes_since_previous_brief", {}, "rules")
    if re.search(r"which products|what.*at risk|products at risk|summary|status|could run out|will run out", lower):
        return RoutedCall("get_brief_summary", {}, "rules")
    if product and re.search(r"changed|became|moved|risk", lower):
        return with_product("compare_product_across_briefs")
    return RoutedCall("unsupported", {}, "rules", reason="outside_capabilities")
