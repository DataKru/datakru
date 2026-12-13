"""Shared LLM provider layer for Shift (workflow interpretation and Ask Shift).

One place decides whether a model may be called, with which credentials, against which endpoint, and
how failures are reported. Both Shift entry points go through ``call_json``; nothing else in Shift talks
to a provider.

Safety rules enforced here:
- Credentials come from the environment only, are never logged, never returned to callers, and are never
  included in diagnostics. Provider error text is never forwarded (it can echo key fragments).
- A credential is only sent to the endpoint it was configured for. Fallback keys (``OPENAI_API_KEY``,
  ``SARVAM_API_KEY``) are only used with that provider's own host; ``SHIFT_LLM_API_KEY`` is explicit.
- The model only ever returns JSON that callers validate against a strict schema. It never runs code,
  SQL, shell commands or file operations; this module has no tool execution at all.
- Calls are bounded: per-request timeout, at most one retry for transient transport faults, no retry on
  auth/rate-limit/bad-request, and a circuit breaker so a failing provider is not called repeatedly.

The deterministic rules engine stays the fallback for every failure reason returned here.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import threading
import time
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional, Tuple
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

# ---- providers ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class ProviderSpec:
    name: str
    default_base_url: Optional[str]
    allowed_hosts: Optional[frozenset]  # None = any https host (operator supplied)
    default_model: Optional[str]
    structured_mode: str  # json_schema | json_object | prompt
    key_fallback_envs: Tuple[str, ...]
    sends_subscription_header: bool = False
    verified: bool = False  # True only for providers whose live behaviour has been demonstrated here
    default_reasoning_effort: Optional[str] = None  # sent as reasoning_effort on Chat Completions


PROVIDERS: Dict[str, ProviderSpec] = {
    "openai": ProviderSpec(
        name="openai",
        default_base_url="https://api.openai.com/v1",
        allowed_hosts=frozenset({"api.openai.com"}),
        default_model="gpt-6-luna",
        structured_mode="json_schema",
        key_fallback_envs=("OPENAI_API_KEY",),
        default_reasoning_effort="none",
    ),
    # Sarvam exposes an OpenAI-compatible chat endpoint. Strict JSON schema output is not assumed, so the
    # prompt carries the schema and every response is validated locally before use.
    "sarvam": ProviderSpec(
        name="sarvam",
        default_base_url="https://api.sarvam.ai/v1",
        allowed_hosts=frozenset({"api.sarvam.ai"}),
        default_model="sarvam-105b",
        structured_mode="prompt",
        key_fallback_envs=("SARVAM_API_KEY", "SARVAM_API_SUBSCRIPTION_KEY"),
        sends_subscription_header=True,
    ),
    # Any other OpenAI-compatible server (vLLM, Ollama, a gateway). Endpoint, model and key must be explicit.
    "openai_compatible": ProviderSpec(
        name="openai_compatible",
        default_base_url=None,
        allowed_hosts=None,
        default_model=None,
        structured_mode="json_object",
        key_fallback_envs=(),
    ),
}

_PROVIDER_ALIASES = {
    "openai-compatible": "openai_compatible",
    "compatible": "openai_compatible",
    "custom": "openai_compatible",
    "sarvam-ai": "sarvam",
}

# Standard-tier USD per 1M tokens: (input, output, cached input). Only prices that were read from the
# provider's own pricing page are listed; anything else needs SHIFT_LLM_PRICE_* or its cost is reported
# as unknown (never guessed). Source: https://platform.openai.com/docs/pricing (checked 2026-12-13).
VERIFIED_PRICES: Dict[Tuple[str, str], Tuple[float, float, float]] = {
    ("openai", "gpt-6-luna"): (0.10, 0.50, 0.01),
}
REASONING_EFFORTS = ("none", "minimal", "low", "medium", "high", "xhigh", "max")

_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/\-]{0,99}$")
_LOOPBACK = {"localhost", "127.0.0.1", "::1"}
_TRUE = ("1", "true", "yes", "on")

DEFAULT_TIMEOUT_SECONDS = 15.0
DEFAULT_MAX_RETRIES = 1
DEFAULT_MAX_OUTPUT_TOKENS = 300


@dataclass
class LLMConfig:
    status: str  # ready | disabled | no_api_key | invalid_config
    provider: Optional[str] = None
    model: Optional[str] = None
    base_url: Optional[str] = None
    endpoint_host: Optional[str] = None
    api_key: Optional[str] = field(default=None, repr=False)
    key_source: Optional[str] = None  # the NAME of the env var, never its value
    structured_mode: str = "prompt"
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    max_retries: int = DEFAULT_MAX_RETRIES
    max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS
    sends_subscription_header: bool = False
    verified_provider: bool = False
    reasoning_effort: Optional[str] = None
    price_input_per_m: Optional[float] = None
    price_output_per_m: Optional[float] = None
    price_cached_per_m: Optional[float] = None
    pricing_source: Optional[str] = None  # "verified:<url>" | "env" | None
    daily_budget_usd: Optional[float] = None
    error: Optional[str] = None  # operator-facing reason, logged only; never sent to clients

    @property
    def ready(self) -> bool:
        return self.status == "ready"

    def fingerprint(self) -> str:
        digest = hashlib.sha256((self.api_key or "").encode()).hexdigest()[:10] if self.api_key else "-"
        return f"{self.provider}|{self.endpoint_host}|{self.model}|{digest}"

    def public(self) -> Dict[str, Any]:
        """Safe to show an authenticated user: no key, no key source, no full URL."""
        return {
            "status": self.status,
            "provider": self.provider,
            "model": self.model,
            "structured_mode": self.structured_mode,
            "reasoning_effort": self.reasoning_effort,
            "pricing_known": self.price_input_per_m is not None and self.price_output_per_m is not None,
            "daily_budget_usd": self.daily_budget_usd,
        }

    def __repr__(self) -> str:  # defensive: never print the key even by accident
        return (
            f"LLMConfig(status={self.status!r}, provider={self.provider!r}, model={self.model!r}, "
            f"endpoint_host={self.endpoint_host!r}, key_source={self.key_source!r})"
        )


def _env(env: Dict[str, str], name: str) -> str:
    return (env.get(name) or "").strip()


def _float_env(env: Dict[str, str], name: str, default: float, low: float, high: float) -> float:
    raw = _env(env, name)
    if not raw:
        return default
    try:
        return max(low, min(high, float(raw)))
    except ValueError:
        return default


def _int_env(env: Dict[str, str], name: str, default: int, low: int, high: int) -> int:
    raw = _env(env, name)
    if not raw:
        return default
    try:
        return max(low, min(high, int(raw)))
    except ValueError:
        return default


def _optional_price(env: Dict[str, str], name: str) -> Optional[float]:
    raw = _env(env, name)
    if not raw:
        return None
    try:
        value = float(raw)
    except ValueError:
        return None
    return value if 0 <= value <= 10000 else None


def _valid_key(key: str) -> bool:
    return 8 <= len(key) <= 512 and key.isprintable() and not any(ch.isspace() for ch in key)


def get_config(env: Optional[Dict[str, str]] = None) -> LLMConfig:
    """Resolve and validate the provider configuration. Never raises; check ``.status``."""
    env = dict(os.environ) if env is None else env

    provider_raw = (_env(env, "SHIFT_LLM_PROVIDER") or "openai").lower()
    provider_name = _PROVIDER_ALIASES.get(provider_raw, provider_raw)
    spec = PROVIDERS.get(provider_name)

    timeout = _float_env(env, "SHIFT_LLM_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS, 2.0, 60.0)
    retries = _int_env(env, "SHIFT_LLM_MAX_RETRIES", DEFAULT_MAX_RETRIES, 0, 2)
    max_tokens = _int_env(env, "SHIFT_LLM_MAX_OUTPUT_TOKENS", DEFAULT_MAX_OUTPUT_TOKENS, 64, 1000)

    if _env(env, "SHIFT_LLM_DISABLED").lower() in _TRUE:
        return LLMConfig(status="disabled", provider=provider_name, timeout_seconds=timeout, max_retries=retries)

    if spec is None:
        return LLMConfig(
            status="invalid_config",
            provider=provider_name,
            error=f"Unknown SHIFT_LLM_PROVIDER {provider_raw!r}. Use one of: {', '.join(sorted(PROVIDERS))}.",
        )

    model = _env(env, "SHIFT_LLM_MODEL") or spec.default_model or ""
    base_url = _env(env, "SHIFT_LLM_BASE_URL") or spec.default_base_url or ""

    def invalid(message: str) -> LLMConfig:
        return LLMConfig(
            status="invalid_config",
            provider=spec.name,
            model=model or None,
            error=message,
            timeout_seconds=timeout,
            max_retries=retries,
        )

    if not model:
        return invalid("SHIFT_LLM_MODEL is required for this provider.")
    if not _MODEL_RE.match(model):
        return invalid("SHIFT_LLM_MODEL contains unsupported characters.")
    if not base_url:
        return invalid("SHIFT_LLM_BASE_URL is required for provider 'openai_compatible'.")

    parsed = urlparse(base_url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in ("https", "http") or not host:
        return invalid("SHIFT_LLM_BASE_URL must be an absolute http(s) URL.")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        return invalid("SHIFT_LLM_BASE_URL must not contain credentials, query strings or fragments.")
    if parsed.scheme == "http" and host not in _LOOPBACK:
        return invalid("SHIFT_LLM_BASE_URL must use https (plain http is only allowed for localhost).")
    if spec.allowed_hosts is not None and host not in spec.allowed_hosts:
        return invalid(
            f"Host {host!r} is not an official {spec.name} endpoint. Credentials are only sent to "
            f"{', '.join(sorted(spec.allowed_hosts))} for provider {spec.name!r}. For another "
            "OpenAI-compatible endpoint set SHIFT_LLM_PROVIDER=openai_compatible and SHIFT_LLM_API_KEY."
        )

    key = _env(env, "SHIFT_LLM_API_KEY")
    key_source = "SHIFT_LLM_API_KEY" if key else None
    if not key:
        # Fallback keys belong to one vendor and are only used against that vendor's own host (checked above).
        for name in spec.key_fallback_envs:
            candidate = _env(env, name)
            if candidate:
                key, key_source = candidate, name
                break
    if not key:
        return LLMConfig(
            status="no_api_key",
            provider=spec.name,
            model=model,
            base_url=base_url,
            endpoint_host=host,
            structured_mode=spec.structured_mode,
            timeout_seconds=timeout,
            max_retries=retries,
        )
    if not _valid_key(key):
        return invalid("The configured API key has an invalid format (whitespace, control characters or length).")

    effort_raw = _env(env, "SHIFT_LLM_REASONING_EFFORT").lower()
    if effort_raw in ("off", "unset", "omit", "default"):
        effort: Optional[str] = None
    elif effort_raw:
        if effort_raw not in REASONING_EFFORTS:
            return invalid(f"SHIFT_LLM_REASONING_EFFORT must be one of {', '.join(REASONING_EFFORTS)} (or 'off').")
        effort = effort_raw
    else:
        effort = spec.default_reasoning_effort

    p_in = _optional_price(env, "SHIFT_LLM_PRICE_INPUT_PER_M")
    p_out = _optional_price(env, "SHIFT_LLM_PRICE_OUTPUT_PER_M")
    p_cached = _optional_price(env, "SHIFT_LLM_PRICE_CACHED_INPUT_PER_M")
    pricing_source = None
    if p_in is not None and p_out is not None:
        pricing_source = "env"
        p_cached = p_cached if p_cached is not None else p_in
    else:
        known = VERIFIED_PRICES.get((spec.name, model.lower()))
        if known:
            p_in, p_out, p_cached = known
            pricing_source = "verified:https://platform.openai.com/docs/pricing"
        else:
            p_in = p_out = p_cached = None
    budget = _float_env(env, "SHIFT_LLM_DAILY_BUDGET_USD", 0.0, 0.0, 100000.0) or None

    structured = _env(env, "SHIFT_LLM_STRUCTURED_MODE").lower() or spec.structured_mode
    if structured not in ("json_schema", "json_object", "prompt"):
        structured = spec.structured_mode

    return LLMConfig(
        status="ready",
        provider=spec.name,
        model=model,
        base_url=base_url.rstrip("/"),
        endpoint_host=host,
        api_key=key,
        key_source=key_source,
        structured_mode=structured,
        timeout_seconds=timeout,
        max_retries=retries,
        max_output_tokens=max_tokens,
        sends_subscription_header=spec.sends_subscription_header,
        verified_provider=spec.verified,
        reasoning_effort=effort,
        price_input_per_m=p_in,
        price_output_per_m=p_out,
        price_cached_per_m=p_cached,
        pricing_source=pricing_source,
        daily_budget_usd=budget,
    )


# ---- diagnostics ----------------------------------------------------------------------------------


def base_meta(cfg: LLMConfig) -> Dict[str, Any]:
    """Diagnostics skeleton. Contains no credential, no key source name and no full URL."""
    return {
        "provider": cfg.provider,
        "model": cfg.model,
        "used_model": False,
        "fallback_reason": None,
        "latency_ms": None,
        "prompt_tokens": None,
        "completion_tokens": None,
        "total_tokens": None,
        "reasoning_tokens": None,
        "cached_tokens": None,
        "cost_usd": None,
        "pricing_source": cfg.pricing_source,
        "reasoning_effort": cfg.reasoning_effort,
        "response_model": None,
        "response_id": None,
        "attempts": 0,
        "retries": 0,
        "cost_nanousd": None,
        "structured_mode": cfg.structured_mode,
    }


@dataclass
class LLMOutcome:
    ok: bool
    data: Optional[Dict[str, Any]]
    meta: Dict[str, Any]

    def reject(self, reason: str) -> "LLMOutcome":
        """The model answered but the answer failed validation: not a successful model use."""
        self.ok = False
        self.data = None
        self.meta["used_model"] = False
        self.meta["fallback_reason"] = reason
        return self


# ---- transport --------------------------------------------------------------------------------------


class ProviderError(Exception):
    """A provider call failed. ``reason`` is a stable code; the provider's text is intentionally dropped."""

    def __init__(self, reason: str, *, status: Optional[int] = None, retry_after: Optional[float] = None):
        super().__init__(reason)
        self.reason = reason
        self.status = status
        self.retry_after = retry_after


@dataclass
class RawResponse:
    content: str
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    reasoning_tokens: Optional[int] = None
    cached_tokens: Optional[int] = None
    response_model: Optional[str] = None
    response_id: Optional[str] = None


_NEW_STYLE_MODELS = ("o1", "o3", "o4", "gpt-5", "gpt-6")
_CLIENTS: Dict[str, Any] = {}
_CLIENTS_LOCK = threading.Lock()


def _client_for(cfg: LLMConfig):
    from openai import OpenAI, Timeout  # Timeout is the SDK's own type; never import httpx directly here

    fp = f"{cfg.fingerprint()}|{cfg.timeout_seconds}|{cfg.base_url}"
    with _CLIENTS_LOCK:
        client = _CLIENTS.get(fp)
        if client is None:
            headers = {"api-subscription-key": cfg.api_key} if cfg.sends_subscription_header else None
            client = OpenAI(
                api_key=cfg.api_key,
                base_url=cfg.base_url,
                timeout=Timeout(cfg.timeout_seconds, connect=min(5.0, cfg.timeout_seconds)),
                max_retries=0,  # retries are decided here, not by the SDK
                default_headers=headers,
            )
            if len(_CLIENTS) > 8:
                _CLIENTS.clear()
            _CLIENTS[fp] = client
        return client


def _transport(
    cfg: LLMConfig,
    messages: list,
    response_format: Optional[dict],
    reasoning_effort: Optional[str] = None,
) -> RawResponse:
    """One chat-completions request. Maps every SDK failure to a ProviderError reason."""
    import openai

    client = _client_for(cfg)
    kwargs: Dict[str, Any] = {"model": cfg.model, "messages": messages}
    new_style = (cfg.model or "").lower().startswith(_NEW_STYLE_MODELS)
    if cfg.provider == "openai":
        kwargs["max_completion_tokens"] = cfg.max_output_tokens
    else:
        kwargs["max_tokens"] = cfg.max_output_tokens
    if not new_style:
        kwargs["temperature"] = 0
    if response_format:
        kwargs["response_format"] = response_format
    if reasoning_effort:
        kwargs["reasoning_effort"] = reasoning_effort  # Chat Completions parameter; "none" = no reasoning pass
    try:
        resp = client.chat.completions.create(**kwargs)
    except openai.AuthenticationError as exc:
        raise ProviderError("auth_failed", status=getattr(exc, "status_code", 401)) from None
    except openai.PermissionDeniedError as exc:
        raise ProviderError("auth_failed", status=getattr(exc, "status_code", 403)) from None
    except openai.RateLimitError as exc:
        code = getattr(exc, "code", None)
        reason = "quota_exceeded" if code == "insufficient_quota" else "rate_limited"
        retry_after = None
        try:
            retry_after = float(exc.response.headers.get("retry-after"))
        except Exception:
            retry_after = None
        raise ProviderError(reason, status=429, retry_after=retry_after) from None
    except openai.APITimeoutError:
        raise ProviderError("timeout") from None
    except openai.APIConnectionError:
        raise ProviderError("provider_unreachable") from None
    except openai.NotFoundError as exc:
        raise ProviderError("model_not_found", status=getattr(exc, "status_code", 404)) from None
    except openai.BadRequestError as exc:
        text = str(getattr(exc, "message", "") or "").lower()
        if "reasoning_effort" in text or "reasoning effort" in text:
            raise ProviderError("reasoning_effort_unsupported", status=400) from None
        if "response_format" in text or "json_schema" in text or "json_object" in text:
            raise ProviderError("structured_output_unsupported", status=400) from None
        raise ProviderError("bad_request", status=400) from None
    except openai.APIStatusError as exc:
        status = getattr(exc, "status_code", None)
        reason = "provider_error" if status and status >= 500 else "provider_unavailable"
        raise ProviderError(reason, status=status) from None
    except Exception:
        raise ProviderError("provider_unavailable") from None

    choice = resp.choices[0] if getattr(resp, "choices", None) else None
    content = (getattr(getattr(choice, "message", None), "content", None) or "") if choice else ""
    usage = getattr(resp, "usage", None)
    completion_details = getattr(usage, "completion_tokens_details", None)
    prompt_details = getattr(usage, "prompt_tokens_details", None)
    return RawResponse(
        content=content,
        prompt_tokens=getattr(usage, "prompt_tokens", None),
        completion_tokens=getattr(usage, "completion_tokens", None),
        total_tokens=getattr(usage, "total_tokens", None),
        reasoning_tokens=getattr(completion_details, "reasoning_tokens", None),
        cached_tokens=getattr(prompt_details, "cached_tokens", None),
        response_model=_safe_str(getattr(resp, "model", None)),
        response_id=_safe_str(getattr(resp, "id", None)),
    )


def _safe_str(value: Any) -> Optional[str]:
    text = str(value) if value else ""
    return text[:80] if re.fullmatch(r"[A-Za-z0-9._:\-/]{1,80}", text) else None


# ---- circuit breaker ----------------------------------------------------------------------------------

_BREAKER: Dict[str, Dict[str, Any]] = {}
_BREAKER_LOCK = threading.Lock()
_AUTH_COOLDOWN = 300.0
_RATE_COOLDOWN_DEFAULT = 30.0
_RATE_COOLDOWN_MAX = 120.0
_TRANSIENT_COOLDOWN = 30.0
_TRANSIENT_THRESHOLD = 3


def reset_state() -> None:
    """Forget breaker state, spend counters and cached clients (tests, config reloads)."""
    with _SPEND_LOCK:
        _SPEND.update(day=None, usd=0.0, requests=0)
    _SHARED.update(at=0.0, usd=0.0, day=None)
    with _BREAKER_LOCK:
        _BREAKER.clear()
    with _CLIENTS_LOCK:
        _CLIENTS.clear()


def _breaker_open(fp: str) -> Optional[str]:
    with _BREAKER_LOCK:
        state = _BREAKER.get(fp)
        if not state:
            return None
        if state.get("until", 0) > time.monotonic():
            return state.get("reason")
        if state.get("until"):
            _BREAKER.pop(fp, None)
        return None


def _breaker_record_failure(fp: str, err: ProviderError) -> None:
    now = time.monotonic()
    with _BREAKER_LOCK:
        state = _BREAKER.setdefault(fp, {"count": 0, "until": 0.0, "reason": None})
        if err.reason in ("auth_failed", "model_not_found", "quota_exceeded"):
            state.update(until=now + _AUTH_COOLDOWN, reason=err.reason)
        elif err.reason == "rate_limited":
            wait = min(_RATE_COOLDOWN_MAX, max(1.0, err.retry_after or _RATE_COOLDOWN_DEFAULT))
            state.update(until=now + wait, reason=err.reason)
        elif err.reason in ("timeout", "provider_unreachable", "provider_error"):
            state["count"] = state.get("count", 0) + 1
            if state["count"] >= _TRANSIENT_THRESHOLD:
                state.update(until=now + _TRANSIENT_COOLDOWN, reason=err.reason, count=0)


def _breaker_record_success(fp: str) -> None:
    with _BREAKER_LOCK:
        _BREAKER.pop(fp, None)


# ---- spend tracking and budget ------------------------------------------------------------------------

_SPEND_LOCK = threading.Lock()
_SPEND: Dict[str, Any] = {"day": None, "usd": 0.0, "requests": 0}


def cost_usd(cfg: LLMConfig, prompt_tokens, completion_tokens, cached_tokens=0) -> Optional[float]:
    """Actual cost of one response from provider-reported usage and the configured price; None if unpriced.

    Reasoning tokens are part of completion_tokens (billed as output). Cached input is billed at its own rate.
    """
    if cfg.price_input_per_m is None or cfg.price_output_per_m is None:
        return None
    if prompt_tokens is None or completion_tokens is None:
        return None
    cached = min(int(cached_tokens or 0), int(prompt_tokens))
    uncached = int(prompt_tokens) - cached
    cached_rate = cfg.price_cached_per_m if cfg.price_cached_per_m is not None else cfg.price_input_per_m
    return (uncached * cfg.price_input_per_m + cached * cached_rate + int(completion_tokens) * cfg.price_output_per_m) / 1e6


def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def spend_snapshot() -> Dict[str, Any]:
    """Process-wide spend for the current UTC day (per replica)."""
    with _SPEND_LOCK:
        if _SPEND["day"] != _today():
            _SPEND.update(day=_today(), usd=0.0, requests=0)
        return dict(_SPEND)


def _record_spend(amount: float) -> None:
    with _SPEND_LOCK:
        if _SPEND["day"] != _today():
            _SPEND.update(day=_today(), usd=0.0, requests=0)
        _SPEND["usd"] += amount
        _SPEND["requests"] += 1


# Optional shared view of today's spend (the persistent usage ledger), so the cap also holds across restarts
# and replicas. The local counter still covers calls whose ledger row is not written yet; the larger wins.
_SPEND_LOADER: Optional[Callable[[], Optional[float]]] = None
_SHARED = {"at": 0.0, "usd": 0.0, "day": None}
_SHARED_REFRESH_SECONDS = 20.0


def set_spend_loader(loader: Optional[Callable[[], Optional[float]]]) -> None:
    global _SPEND_LOADER
    _SPEND_LOADER = loader
    _SHARED.update(at=0.0, usd=0.0, day=None)


def _shared_spend() -> float:
    if _SPEND_LOADER is None or os.getenv("SHIFT_LLM_BUDGET_SHARED", "1").lower() in ("0", "false", "no"):
        return 0.0
    now = time.monotonic()
    if _SHARED["day"] != _today() or now - _SHARED["at"] > _SHARED_REFRESH_SECONDS:
        try:
            value = _SPEND_LOADER()
        except Exception:  # the guard must never depend on the database being reachable
            value = None
        _SHARED.update(at=now, day=_today(), usd=float(value) if value is not None else _SHARED["usd"])
    return float(_SHARED["usd"])


def current_spend_usd() -> float:
    return max(spend_snapshot()["usd"], _shared_spend())


# A scheduled / deterministic code path runs inside ``no_model_calls``: any attempt to reach a model is
# refused here (and counted), which both enforces and *measures* "scheduled processing makes no model calls".
_NO_MODEL: ContextVar[Optional[Dict[str, Any]]] = ContextVar("shift_no_model", default=None)


@contextmanager
def no_model_calls(scope: str):
    guard = {"scope": scope, "blocked": 0}
    token = _NO_MODEL.set(guard)
    try:
        yield guard
    finally:
        _NO_MODEL.reset(token)


def _budget_block(cfg: LLMConfig, system: str, user: str) -> Optional[str]:
    """Refuse a call that could push today's spend past the configured cap (worst case: full output)."""
    if not cfg.daily_budget_usd:
        return None
    if cfg.price_input_per_m is None or cfg.price_output_per_m is None:
        return "pricing_unknown"  # a budget cannot be enforced without a price, so no paid call is made
    worst_in = (len(system) + len(user)) / 3.0  # generous tokens estimate
    worst = (worst_in * cfg.price_input_per_m + cfg.max_output_tokens * cfg.price_output_per_m) / 1e6
    if current_spend_usd() + worst > cfg.daily_budget_usd:
        return "budget_exhausted"
    return None


# ---- parsing ------------------------------------------------------------------------------------------

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.I)
_THINK = re.compile(r"<think>.*?</think>", re.S | re.I)


def extract_json_object(text: str) -> Optional[Dict[str, Any]]:
    """Parse the first JSON object in a model reply. Tolerates fences and reasoning blocks."""
    if not text:
        return None
    cleaned = _THINK.sub("", text).strip()
    cleaned = _FENCE.sub("", cleaned).strip()
    start = cleaned.find("{")
    if start < 0:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(cleaned[start:])
    except ValueError:
        return None
    return obj if isinstance(obj, dict) else None


# ---- main entry ---------------------------------------------------------------------------------------


def _response_format(cfg: LLMConfig, task: str, schema: Dict[str, Any], mode: str) -> Optional[dict]:
    if mode == "json_schema":
        return {"type": "json_schema", "json_schema": {"name": task, "strict": True, "schema": schema}}
    if mode == "json_object":
        return {"type": "json_object"}
    return None


def call_json(
    task: str,
    system: str,
    user: str,
    schema: Dict[str, Any],
    *,
    config: Optional[LLMConfig] = None,
) -> LLMOutcome:
    """Ask the configured model for one JSON object. Never raises.

    ``used_model`` in the returned meta is True only when the provider answered with a JSON object. Callers
    must validate ``data`` and call ``outcome.reject(reason)`` if it is not acceptable, so a rejected answer
    is never reported as a successful model use.
    """
    cfg = config or get_config()
    meta = base_meta(cfg)
    meta["usage_event_id"] = uuid.uuid4().hex  # idempotency key for the usage ledger (one per call_json)

    guard = _NO_MODEL.get()
    if guard is not None:
        guard["blocked"] += 1
        meta["fallback_reason"] = "blocked_scheduled"
        return LLMOutcome(False, None, meta)

    if not cfg.ready:
        meta["fallback_reason"] = {"disabled": "disabled", "no_api_key": "no_api_key"}.get(cfg.status, "invalid_config")
        if cfg.status == "invalid_config" and cfg.error:
            logger.warning("Shift LLM configuration rejected: %s", cfg.error)
        return LLMOutcome(False, None, meta)

    fp = cfg.fingerprint()
    open_reason = _breaker_open(fp)
    if open_reason:
        meta["fallback_reason"] = open_reason
        meta["circuit_open"] = True
        return LLMOutcome(False, None, meta)

    blocked = _budget_block(cfg, system, user)
    if blocked:
        meta["fallback_reason"] = blocked
        return LLMOutcome(False, None, meta)

    mode = cfg.structured_mode
    effort = cfg.reasoning_effort
    system_text = system
    if mode in ("prompt", "json_object"):
        system_text = (
            system
            + "\nReply with exactly one JSON object and nothing else. It must match this JSON Schema:\n"
            + json.dumps(schema, separators=(",", ":"))
        )
    messages = [{"role": "system", "content": system_text}, {"role": "user", "content": user}]

    started = time.monotonic()
    attempts = 0
    transient_retries = 0
    retries_left = cfg.max_retries
    can_downgrade = mode != "prompt"
    raw: Optional[RawResponse] = None
    last_err: Optional[ProviderError] = None
    downgraded = False
    while True:
        attempts += 1
        try:
            raw = _transport(cfg, messages, _response_format(cfg, task, schema, mode), effort)
            last_err = None
            break
        except ProviderError as err:
            last_err = err
            if err.reason == "reasoning_effort_unsupported" and effort:
                # A rejected request is not billed: retry once without the reasoning parameter.
                effort = None
                meta["reasoning_effort"] = None
                continue
            if err.reason == "structured_output_unsupported" and can_downgrade:
                # A rejected request is not billed: retry once without response_format, schema in the prompt.
                can_downgrade = False
                downgraded = True
                mode = "prompt"
                messages = [
                    {
                        "role": "system",
                        "content": system
                        + "\nReply with exactly one JSON object and nothing else. It must match this JSON Schema:\n"
                        + json.dumps(schema, separators=(",", ":")),
                    },
                    messages[1],
                ]
                continue
            if err.reason in ("timeout", "provider_unreachable", "provider_error") and retries_left > 0:
                retries_left -= 1
                transient_retries += 1
                time.sleep(0.4)
                continue
            break
    meta["attempts"] = attempts
    meta["retries"] = transient_retries
    meta["latency_ms"] = int((time.monotonic() - started) * 1000)
    if downgraded:
        meta["structured_mode"] = "prompt"

    if raw is None:
        err = last_err or ProviderError("provider_unavailable")
        _breaker_record_failure(fp, err)
        meta["fallback_reason"] = err.reason
        if err.status:
            meta["http_status"] = err.status
        logger.info(
            "Shift LLM call failed task=%s provider=%s model=%s reason=%s status=%s latency_ms=%s",
            task, cfg.provider, cfg.model, err.reason, err.status, meta["latency_ms"],
        )
        return LLMOutcome(False, None, meta)

    _breaker_record_success(fp)
    meta["prompt_tokens"] = raw.prompt_tokens
    meta["completion_tokens"] = raw.completion_tokens
    meta["total_tokens"] = raw.total_tokens
    meta["reasoning_tokens"] = raw.reasoning_tokens
    meta["cached_tokens"] = raw.cached_tokens
    meta["response_model"] = raw.response_model
    meta["response_id"] = raw.response_id
    spent = cost_usd(cfg, raw.prompt_tokens, raw.completion_tokens, raw.cached_tokens)
    # Full precision internally (an exact integer of 1e-9 USD for the ledger); round only for display.
    meta["cost_usd"] = spent
    meta["cost_nanousd"] = int(round(spent * 1e9)) if spent is not None else None
    _record_spend(spent or 0.0)

    parsed = extract_json_object(raw.content)
    if parsed is None:
        meta["fallback_reason"] = "malformed_output"
        logger.info("Shift LLM returned non-JSON task=%s provider=%s model=%s", task, cfg.provider, cfg.model)
        return LLMOutcome(False, None, meta)

    meta["used_model"] = True
    logger.info(
        "Shift LLM call ok task=%s provider=%s model=%s latency_ms=%s tokens=%s",
        task, cfg.provider, cfg.model, meta["latency_ms"], raw.total_tokens,
    )
    return LLMOutcome(True, parsed, meta)


# ---- local credentials file (development only) ---------------------------------------------------------

LOCAL_ENV_FILE = ".openaienv"


def load_local_env_file(path: Optional[str] = None) -> Tuple[bool, list]:
    """Load provider settings from a git-ignored local file into the process environment.

    Development convenience only: skipped when ENVIRONMENT=production or SHIFT_LLM_NO_LOCAL_ENV is set, never
    prints values. Variables in the file replace same-named ones from the shell (SHIFT_LLM_DISABLED=1 still wins). Returns (loaded, variable_names).
    Production gets its key from a Kubernetes secret instead.
    """
    if os.getenv("ENVIRONMENT", "").lower() == "production" or os.getenv("SHIFT_LLM_NO_LOCAL_ENV"):
        return False, []
    from pathlib import Path

    target = Path(path) if path else Path(__file__).resolve().parents[3] / LOCAL_ENV_FILE
    if not target.is_file():
        return False, []
    try:
        from dotenv import dotenv_values
    except ImportError:  # pragma: no cover
        return False, []
    names = []
    for name, value in dotenv_values(target).items():
        if name in ("SHIFT_LLM_DISABLED", "SHIFT_LLM_NO_LOCAL_ENV") and name in os.environ:
            continue  # an explicit operator switch in the shell always wins
        if value:
            os.environ[name] = value  # the local file is the developer's explicit choice for this checkout
            names.append(name)
    return bool(names), names


# ---- operator CLI ---------------------------------------------------------------------------------------


def _cli(argv: list) -> int:
    """python -m app.services.shift.llm --check | --ping

    --check validates configuration only (no network, no key printed).
    --ping makes ONE bounded live request with a fixed synthetic prompt and prints the safe diagnostics.
    """
    load_local_env_file()
    cfg = get_config()
    print(json.dumps({"config": cfg.public(), "endpoint_host": cfg.endpoint_host, "key_present": bool(cfg.api_key),
                      "key_source": cfg.key_source, "timeout_seconds": cfg.timeout_seconds,
                      "max_retries": cfg.max_retries, "problem": cfg.error}, indent=2))
    if "--ping" not in argv:
        return 0 if cfg.ready else 1
    schema = {
        "type": "object",
        "properties": {"ok": {"type": "boolean"}},
        "required": ["ok"],
        "additionalProperties": False,
    }
    out = call_json("shift_ping", "Return JSON {\"ok\": true}.", "ping", schema, config=cfg)
    print(json.dumps({"ok": out.ok, "meta": out.meta}, indent=2))
    return 0 if out.ok else 2


if __name__ == "__main__":
    import sys

    sys.exit(_cli(sys.argv[1:]))
