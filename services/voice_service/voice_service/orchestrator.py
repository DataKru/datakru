import logging
import re
from http.cookies import SimpleCookie
from typing import Any

import httpx

from voice_service.monolith_client import MonolithClient
from voice_service.schemas import ParsedVoiceCommand, VoiceActionResult, VoiceIntent

logger = logging.getLogger(__name__)

INTENT_CATALOG = {
    VoiceIntent.HELP: {
        "action_name": "show_help",
        "requires_confirmation": False,
        "required_entities": [],
        "examples": ["help", "what voice commands can you handle"],
    },
    VoiceIntent.RUN_QUALITY: {
        "action_name": "run_quality_checks",
        "requires_confirmation": True,
        "required_entities": ["file_path"],
        "examples": [
            "run quality on uploads/sales.csv",
            "check data quality for uploads/customers.csv",
        ],
    },
    VoiceIntent.RUN_PIPELINE: {
        "action_name": "run_pipeline",
        "requires_confirmation": True,
        "required_entities": ["file_path"],
        "examples": ["run pipeline for uploads/orders.csv"],
    },
    VoiceIntent.LINEAGE_LOOKUP: {
        "action_name": "search_lineage",
        "requires_confirmation": False,
        "required_entities": ["file_name"],
        "examples": ["show lineage for orders.csv", "search lineage for orders.csv"],
    },
    VoiceIntent.EDA_SUMMARY: {
        "action_name": "run_auto_eda",
        "requires_confirmation": True,
        "required_entities": ["file_path"],
        "examples": ["run eda on uploads/orders.csv", "summarize dataset uploads/sales.csv"],
    },
    VoiceIntent.DASHBOARD_OPEN: {
        "action_name": "open_dashboard",
        "requires_confirmation": False,
        "required_entities": [],
        "examples": ["show my dashboards", "open dashboard 12"],
    },
}

FILE_PATH_PATTERN = re.compile(
    r"(?P<path>(?:/?[\w.\-]+(?:/[\w.\-]+)+\.(?:csv|xlsx|xls|json|parquet)))",
    re.IGNORECASE,
)
FILE_NAME_PATTERN = re.compile(r"(?P<name>[\w.\-]+\.(?:csv|xlsx|xls|json|parquet))", re.IGNORECASE)
DASHBOARD_ID_PATTERN = re.compile(r"dashboard\s+(?P<id>\d+)", re.IGNORECASE)


def _lang_is_hi(language: str | None) -> bool:
    if not language:
        return False
    return language.lower().startswith("hi")


def _help_message(language: str | None = None) -> str:
    if _lang_is_hi(language):
        return (
            "Aap mujhse data quality, pipeline, EDA summary, lineage, ya dashboards maang sakte ho. "
            "Path aise do: uploads/sample.csv."
        )
    return (
        "You can ask me to run data quality, run a pipeline, summarize EDA, "
        "look up lineage, or list dashboards. Use a path like uploads/sample.csv."
    )


def _confirm_message(language: str | None = None) -> str:
    if _lang_is_hi(language):
        return "Main ready hoon. Transcript check karke Confirm dabao — tabhi action chalega."
    return "I am ready to continue. Review the transcript and confirm to run this action."


def _success_message(kind: str, language: str | None = None) -> str:
    hi = {
        "quality": "Data quality checks successfully complete ho gaye.",
        "pipeline": "Pipeline successfully complete ho gayi.",
        "eda": "EDA summary successfully complete ho gayi.",
        "lineage_ok": "Lineage lookup complete.",
        "lineage_fail": "Lineage lookup fail ho gaya.",
        "dashboard": "Dashboard request successfully complete ho gayi.",
    }
    en = {
        "quality": "Data quality checks completed successfully.",
        "pipeline": "Pipeline execution completed successfully.",
        "eda": "EDA summary completed successfully.",
        "lineage_ok": "Lineage lookup completed.",
        "lineage_fail": "Lineage lookup failed.",
        "dashboard": "Dashboard request completed successfully.",
    }
    table = hi if _lang_is_hi(language) else en
    return table.get(kind, en.get(kind, "Done."))


def has_session_cookie(cookie_header: str | None) -> bool:
    if not cookie_header:
        return False
    cookie = SimpleCookie()
    cookie.load(cookie_header)
    return "session_token" in cookie


def _build_parsed_command(
    intent: VoiceIntent,
    raw_text: str,
    normalized_text: str,
    entities: dict[str, Any],
    confidence: float,
    assistant_message: str,
) -> ParsedVoiceCommand:
    config = INTENT_CATALOG[intent]
    missing_entities = [entity for entity in config["required_entities"] if not entities.get(entity)]
    return ParsedVoiceCommand(
        intent=intent,
        confidence=confidence,
        raw_text=raw_text,
        normalized_text=normalized_text,
        entities=entities,
        missing_entities=missing_entities,
        requires_confirmation=config["requires_confirmation"],
        assistant_message=assistant_message,
        action_name=config["action_name"],
    )


def _extract_entities(text: str) -> dict[str, Any]:
    entities: dict[str, Any] = {}
    path_match = FILE_PATH_PATTERN.search(text)
    if path_match:
        entities["file_path"] = path_match.group("path")
        entities["file_name"] = entities["file_path"].split("/")[-1]

    name_match = FILE_NAME_PATTERN.search(text)
    if name_match and "file_name" not in entities:
        entities["file_name"] = name_match.group("name")

    dashboard_match = DASHBOARD_ID_PATTERN.search(text)
    if dashboard_match:
        entities["dashboard_id"] = int(dashboard_match.group("id"))

    dataset_match = re.search(r"dataset\s+['\"]?([\w\-./]+)['\"]?", text, re.IGNORECASE)
    if dataset_match:
        entities["dataset_hint"] = dataset_match.group(1)

    return entities


def parse_command(text: str) -> ParsedVoiceCommand:
    normalized = " ".join(text.strip().lower().split())
    if not normalized:
        return ParsedVoiceCommand(
            intent=VoiceIntent.UNKNOWN,
            raw_text=text,
            normalized_text=normalized,
            assistant_message="I did not catch that. Try asking for help.",
        )

    entities = _extract_entities(text)
    if any(k in normalized for k in ("help", "what can you do", "commands")):
        return _build_parsed_command(VoiceIntent.HELP, text, normalized, entities, 0.95, _help_message())
    if "quality" in normalized or "data quality" in normalized:
        return _build_parsed_command(
            VoiceIntent.RUN_QUALITY,
            text,
            normalized,
            entities,
            0.78,
            "I can run data quality checks after you confirm the file path.",
        )
    if "pipeline" in normalized:
        return _build_parsed_command(
            VoiceIntent.RUN_PIPELINE,
            text,
            normalized,
            entities,
            0.76,
            "I can run the pipeline after you confirm the file path.",
        )
    if "lineage" in normalized:
        return _build_parsed_command(
            VoiceIntent.LINEAGE_LOOKUP,
            text,
            normalized,
            entities,
            0.8,
            "I can look up lineage for a file name or dataset.",
        )
    if any(
        term in normalized
        for term in ("eda", "exploratory", "summary", "analytic", "analyze", "analyse", "profile")
    ):
        return _build_parsed_command(
            VoiceIntent.EDA_SUMMARY,
            text,
            normalized,
            entities,
            0.74,
            "I can run an automated EDA summary after you confirm the file path.",
        )
    if "dashboard" in normalized or "visualization" in normalized:
        return _build_parsed_command(
            VoiceIntent.DASHBOARD_OPEN,
            text,
            normalized,
            entities,
            0.72,
            "I can list dashboards or open one by id.",
        )

    return ParsedVoiceCommand(
        intent=VoiceIntent.UNKNOWN,
        raw_text=text,
        normalized_text=normalized,
        assistant_message="I am not sure how to help with that yet. Say 'help' for options.",
    )


def _build_result(
    parsed: ParsedVoiceCommand,
    *,
    ok: bool,
    message: str,
    request_id: str,
    language: str | None = None,
    error: str | None = None,
    data: dict[str, Any] | None = None,
) -> VoiceActionResult:
    return VoiceActionResult(
        ok=ok,
        intent=parsed.intent,
        action_name=parsed.action_name,
        message=message,
        transcript=parsed.raw_text,
        confidence=parsed.confidence,
        requires_confirmation=parsed.requires_confirmation,
        request_id=request_id,
        language=language,
        entities=parsed.entities,
        missing_entities=parsed.missing_entities,
        error=error,
        data=data or {},
    )


async def execute_parsed_command(
    parsed: ParsedVoiceCommand,
    *,
    cookie_header: str | None,
    confirm: bool,
    request_id: str,
    language: str | None = None,
) -> VoiceActionResult:
    if parsed.intent == VoiceIntent.HELP:
        return _build_result(
            parsed,
            ok=True,
            message=_help_message(language),
            request_id=request_id,
            language=language,
            data={"intent_catalog": INTENT_CATALOG},
        )

    if parsed.intent == VoiceIntent.UNKNOWN:
        return _build_result(
            parsed,
            ok=False,
            message=parsed.assistant_message,
            request_id=request_id,
            language=language,
            error="unknown_intent",
        )

    if not has_session_cookie(cookie_header):
        return _build_result(
            parsed,
            ok=False,
            message="Authentication required. Please log in again.",
            request_id=request_id,
            language=language,
            error="auth_required",
        )

    if parsed.missing_entities:
        return _build_result(
            parsed,
            ok=False,
            message=(
                f"I need {', '.join(parsed.missing_entities)} before I can continue. "
                "Try a command like 'run quality on uploads/sample.csv'."
            ),
            request_id=request_id,
            language=language,
            error="missing_entities",
            data={"examples": INTENT_CATALOG[parsed.intent]["examples"]},
        )

    if parsed.requires_confirmation and not confirm:
        return _build_result(
            parsed,
            ok=True,
            message=_confirm_message(language),
            request_id=request_id,
            language=language,
            data={
                "preview_action": parsed.action_name,
                "target": parsed.entities,
                "confirmation_prompt": parsed.assistant_message,
            },
        )

    client = MonolithClient(cookie_header=cookie_header)
    try:
        if parsed.intent == VoiceIntent.RUN_QUALITY:
            payload = await client.run_quality_checks(parsed.entities["file_path"], request_id)
            return _build_result(parsed, ok=True, message=_success_message("quality", language), request_id=request_id, language=language, data=payload)

        if parsed.intent == VoiceIntent.RUN_PIPELINE:
            payload = await client.run_pipeline(parsed.entities["file_path"], request_id)
            return _build_result(parsed, ok=True, message=_success_message("pipeline", language), request_id=request_id, language=language, data=payload)

        if parsed.intent == VoiceIntent.LINEAGE_LOOKUP:
            payload = await client.search_lineage(parsed.entities.get("file_name") or parsed.entities["dataset_hint"], request_id)
            ok = "error" not in payload
            return _build_result(
                parsed,
                ok=ok,
                message=_success_message("lineage_ok" if ok else "lineage_fail", language),
                request_id=request_id,
                language=language,
                error=payload.get("error"),
                data=payload,
            )

        if parsed.intent == VoiceIntent.EDA_SUMMARY:
            payload = await client.run_auto_eda(parsed.entities["file_path"], request_id)
            return _build_result(parsed, ok=True, message=_success_message("eda", language), request_id=request_id, language=language, data=payload)

        if parsed.intent == VoiceIntent.DASHBOARD_OPEN:
            if parsed.entities.get("dashboard_id"):
                payload = await client.get_dashboard_embed_url(parsed.entities["dashboard_id"], request_id)
            else:
                payload = await client.list_dashboards(request_id)
            return _build_result(parsed, ok=True, message=_success_message("dashboard", language), request_id=request_id, language=language, data=payload)
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text
        try:
            payload = exc.response.json()
            detail = payload.get("detail", payload)
        except ValueError:
            payload = {"detail": detail}
        return _build_result(parsed, ok=False, message=str(detail), request_id=request_id, language=language, error="action_failed", data=payload if isinstance(payload, dict) else {"detail": str(payload)})
    except Exception as exc:
        logger.exception("voice microservice action crashed request_id=%s intent=%s", request_id, parsed.intent)
        return _build_result(parsed, ok=False, message="The voice action failed unexpectedly.", request_id=request_id, language=language, error=str(exc))

    return _build_result(parsed, ok=False, message="This voice action is not available yet.", request_id=request_id, language=language, error="unsupported_intent")


async def process_transcript(
    text: str,
    *,
    cookie_header: str | None,
    confirm: bool = False,
    request_id: str = "voice-request",
    language: str | None = None,
) -> VoiceActionResult:
    parsed = parse_command(text)
    return await execute_parsed_command(
        parsed,
        cookie_header=cookie_header,
        confirm=confirm,
        request_id=request_id,
        language=language,
    )
