import logging
from http.cookies import SimpleCookie
from typing import Any

import httpx

from voice_service.brain import brain_enabled, plan_with_sarvam
from voice_service.catalog import (
    INTENT_CATALOG,
    build_parsed_command,
    confirm_message,
    extract_entities,
    help_message,
    success_message,
)
from voice_service.monolith_client import MonolithClient
from voice_service.schemas import ParsedVoiceCommand, VoiceActionResult, VoiceIntent

logger = logging.getLogger(__name__)

# Re-export for tests / external imports
__all__ = [
    "INTENT_CATALOG",
    "has_session_cookie",
    "parse_command",
    "process_transcript",
    "execute_parsed_command",
]


def has_session_cookie(cookie_header: str | None) -> bool:
    if not cookie_header:
        return False
    cookie = SimpleCookie()
    cookie.load(cookie_header)
    return "session_token" in cookie


def parse_command(text: str) -> ParsedVoiceCommand:
    normalized = " ".join(text.strip().lower().split())
    if not normalized:
        return ParsedVoiceCommand(
            intent=VoiceIntent.UNKNOWN,
            raw_text=text,
            normalized_text=normalized,
            assistant_message="I did not catch that. Try asking for help.",
        )

    entities = extract_entities(text)
    if any(k in normalized for k in ("help", "what can you do", "commands")):
        return build_parsed_command(VoiceIntent.HELP, text, normalized, entities, 0.95, help_message())
    if "quality" in normalized or "data quality" in normalized:
        return build_parsed_command(
            VoiceIntent.RUN_QUALITY,
            text,
            normalized,
            entities,
            0.78,
            "I can run data quality checks after you confirm the file path.",
        )
    if "pipeline" in normalized:
        return build_parsed_command(
            VoiceIntent.RUN_PIPELINE,
            text,
            normalized,
            entities,
            0.76,
            "I can run the pipeline after you confirm the file path.",
        )
    if "lineage" in normalized:
        return build_parsed_command(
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
        return build_parsed_command(
            VoiceIntent.EDA_SUMMARY,
            text,
            normalized,
            entities,
            0.74,
            "I can run an automated EDA summary after you confirm the file path.",
        )
    if "dashboard" in normalized or "visualization" in normalized:
        return build_parsed_command(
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


def resolve_command(text: str, *, language: str | None = None) -> tuple[ParsedVoiceCommand, str]:
    """Parse with Sarvam brain when enabled; fall back to rules. Returns (parsed, engine)."""
    if brain_enabled():
        planned = plan_with_sarvam(text, language=language)
        if planned is not None:
            return planned, "sarvam"
        logger.info("voice brain miss — using rule parser")
    return parse_command(text), "rules"


def _build_result(
    parsed: ParsedVoiceCommand,
    *,
    ok: bool,
    message: str,
    request_id: str,
    language: str | None = None,
    error: str | None = None,
    data: dict[str, Any] | None = None,
    engine: str | None = None,
    requires_confirmation: bool | None = None,
) -> VoiceActionResult:
    payload = data or {}
    if engine:
        payload = {**payload, "engine": engine}
    needs_confirm = (
        parsed.requires_confirmation
        if requires_confirmation is None
        else requires_confirmation
    )
    return VoiceActionResult(
        ok=ok,
        intent=parsed.intent,
        action_name=parsed.action_name,
        message=message,
        transcript=parsed.raw_text,
        confidence=parsed.confidence,
        requires_confirmation=needs_confirm,
        request_id=request_id,
        language=language,
        entities=parsed.entities,
        missing_entities=parsed.missing_entities,
        error=error,
        data=payload,
    )


async def execute_parsed_command(
    parsed: ParsedVoiceCommand,
    *,
    cookie_header: str | None,
    confirm: bool,
    request_id: str,
    language: str | None = None,
    engine: str = "rules",
) -> VoiceActionResult:
    if parsed.intent == VoiceIntent.HELP:
        return _build_result(
            parsed,
            ok=True,
            message=help_message(language),
            request_id=request_id,
            language=language,
            data={"intent_catalog": INTENT_CATALOG},
            engine=engine,
        )

    if parsed.intent == VoiceIntent.UNKNOWN:
        clarification = bool((parsed.assistant_message or "").strip())
        if engine == "sarvam" and clarification:
            return _build_result(
                parsed,
                ok=True,
                message=parsed.assistant_message,
                request_id=request_id,
                language=language,
                error=None,
                engine=engine,
                requires_confirmation=False,
            )
        return _build_result(
            parsed,
            ok=False,
            message=parsed.assistant_message or "I am not sure how to help with that yet. Say 'help' for options.",
            request_id=request_id,
            language=language,
            error="unknown_intent",
            engine=engine,
            requires_confirmation=False,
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
            engine=engine,
            requires_confirmation=False,
        )

    if not has_session_cookie(cookie_header):
        return _build_result(
            parsed,
            ok=False,
            message="Authentication required. Please log in again.",
            request_id=request_id,
            language=language,
            error="auth_required",
            engine=engine,
            requires_confirmation=False,
        )

    if parsed.requires_confirmation and not confirm:
        preview_message = parsed.assistant_message or confirm_message(language)
        return _build_result(
            parsed,
            ok=True,
            message=preview_message,
            request_id=request_id,
            language=language,
            data={
                "preview_action": parsed.action_name,
                "target": parsed.entities,
                "confirmation_prompt": parsed.assistant_message,
            },
            engine=engine,
            requires_confirmation=True,
        )

    client = MonolithClient(cookie_header=cookie_header)
    try:
        if parsed.intent == VoiceIntent.RUN_QUALITY:
            payload = await client.run_quality_checks(parsed.entities["file_path"], request_id)
            return _build_result(
                parsed,
                ok=True,
                message=success_message("quality", language),
                request_id=request_id,
                language=language,
                data=payload,
                engine=engine,
                requires_confirmation=False,
            )

        if parsed.intent == VoiceIntent.RUN_PIPELINE:
            payload = await client.run_pipeline(parsed.entities["file_path"], request_id)
            return _build_result(
                parsed,
                ok=True,
                message=success_message("pipeline", language),
                request_id=request_id,
                language=language,
                data=payload,
                engine=engine,
                requires_confirmation=False,
            )

        if parsed.intent == VoiceIntent.LINEAGE_LOOKUP:
            lineage_key = parsed.entities.get("file_name") or parsed.entities.get("dataset_hint")
            if not lineage_key:
                return _build_result(
                    parsed,
                    ok=False,
                    message="I need a file name before I can look up lineage.",
                    request_id=request_id,
                    language=language,
                    error="missing_entities",
                    data={"examples": INTENT_CATALOG[parsed.intent]["examples"]},
                    engine=engine,
                    requires_confirmation=False,
                )
            payload = await client.search_lineage(lineage_key, request_id)
            ok = "error" not in payload
            return _build_result(
                parsed,
                ok=ok,
                message=success_message("lineage_ok" if ok else "lineage_fail", language),
                request_id=request_id,
                language=language,
                error=payload.get("error"),
                data=payload,
                engine=engine,
                requires_confirmation=False,
            )

        if parsed.intent == VoiceIntent.EDA_SUMMARY:
            payload = await client.run_auto_eda(parsed.entities["file_path"], request_id)
            return _build_result(
                parsed,
                ok=True,
                message=success_message("eda", language),
                request_id=request_id,
                language=language,
                data=payload,
                engine=engine,
                requires_confirmation=False,
            )

        if parsed.intent == VoiceIntent.DASHBOARD_OPEN:
            if parsed.entities.get("dashboard_id"):
                payload = await client.get_dashboard_embed_url(parsed.entities["dashboard_id"], request_id)
            else:
                payload = await client.list_dashboards(request_id)
            return _build_result(
                parsed,
                ok=True,
                message=success_message("dashboard", language),
                request_id=request_id,
                language=language,
                data=payload,
                engine=engine,
                requires_confirmation=False,
            )
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text
        try:
            payload = exc.response.json()
            detail = payload.get("detail", payload)
        except ValueError:
            payload = {"detail": detail}
        return _build_result(
            parsed,
            ok=False,
            message=str(detail),
            request_id=request_id,
            language=language,
            error="action_failed",
            data=payload if isinstance(payload, dict) else {"detail": str(payload)},
            engine=engine,
            requires_confirmation=False,
        )
    except Exception as exc:
        logger.exception("voice microservice action crashed request_id=%s intent=%s", request_id, parsed.intent)
        return _build_result(
            parsed,
            ok=False,
            message="The voice action failed unexpectedly.",
            request_id=request_id,
            language=language,
            error=str(exc),
            engine=engine,
        )

    return _build_result(
        parsed,
        ok=False,
        message="This voice action is not available yet.",
        request_id=request_id,
        language=language,
        error="unsupported_intent",
        engine=engine,
    )


async def process_transcript(
    text: str,
    *,
    cookie_header: str | None,
    confirm: bool = False,
    request_id: str = "voice-request",
    language: str | None = None,
) -> VoiceActionResult:
    parsed, engine = resolve_command(text, language=language)
    return await execute_parsed_command(
        parsed,
        cookie_header=cookie_header,
        confirm=confirm,
        request_id=request_id,
        language=language,
        engine=engine,
    )
