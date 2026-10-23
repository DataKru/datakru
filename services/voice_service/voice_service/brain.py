"""Sarvam LLM planner for Disha tool routing. Fail-soft — callers fall back to rules."""
from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, Optional

from voice_service import sarvam
from voice_service.catalog import (
    ACTION_TO_INTENT,
    build_parsed_command,
    extract_entities,
    help_message,
)
from voice_service.schemas import ParsedVoiceCommand, VoiceIntent

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are Disha, DataKru's data assistant.
You only help with these DataKru actions via tools:
- show_help
- run_quality_checks (needs file_path like uploads/sales.csv)
- run_pipeline (needs file_path)
- run_auto_eda (needs file_path) — analytics / EDA / summarize / profile / analyze
- search_lineage (needs file_name like orders.csv)
- open_dashboard (optional dashboard_id)

Rules:
1. Prefer calling exactly one tool when the user wants an action.
2. Never invent file paths or dashboard ids. If a required path/name is missing, still call the tool and omit that field — the app will ask the user.
3. Understand English, Hindi, and Hinglish (including messy speech transcripts).
4. If the request is unrelated to DataKru data tools, call show_help or reply briefly that you can only help with data quality, pipelines, EDA, lineage, and dashboards.
5. Do not claim you uploaded or ran anything yourself — tools are executed by DataKru after confirmation.
"""

TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "show_help",
            "description": "Explain what Disha can do (quality, pipeline, EDA, lineage, dashboards).",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_quality_checks",
            "description": "Run data quality checks on a dataset file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "Dataset path including folder, e.g. uploads/sales.csv",
                    }
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_pipeline",
            "description": "Run the data pipeline for a dataset file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "Dataset path including folder, e.g. uploads/orders.csv",
                    }
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_auto_eda",
            "description": "Run automated EDA / analytics / profile summary on a dataset file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "Dataset path including folder, e.g. uploads/customers.csv",
                    }
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_lineage",
            "description": "Look up data lineage for a file name.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_name": {
                        "type": "string",
                        "description": "File name only, e.g. orders.csv",
                    }
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "open_dashboard",
            "description": "List dashboards or open one by numeric id.",
            "parameters": {
                "type": "object",
                "properties": {
                    "dashboard_id": {
                        "type": "integer",
                        "description": "Optional dashboard id to open",
                    }
                },
                "additionalProperties": False,
            },
        },
    },
]


def brain_enabled() -> bool:
    mode = (os.getenv("VOICE_BRAIN", "off") or "off").strip().lower()
    if mode in ("0", "false", "off", "none", "rules", "rule"):
        return False
    if mode in ("1", "true", "on", "sarvam", "llm"):
        return bool(sarvam.sarvam_api_key())
    return False


def brain_status() -> dict[str, Any]:
    mode = (os.getenv("VOICE_BRAIN", "off") or "off").strip().lower()
    return {
        "mode": mode,
        "enabled": brain_enabled(),
        "provider": "sarvam" if mode in ("1", "true", "on", "sarvam", "llm") else "none",
        "model": os.getenv("SARVAM_CHAT_MODEL", "sarvam-105b"),
        "api_key_configured": bool(sarvam.sarvam_api_key()),
    }


def _default_assistant_message(intent: VoiceIntent, language: str | None) -> str:
    if intent == VoiceIntent.HELP:
        return help_message(language)
    if intent == VoiceIntent.RUN_QUALITY:
        return "I can run data quality checks after you confirm the file path."
    if intent == VoiceIntent.RUN_PIPELINE:
        return "I can run the pipeline after you confirm the file path."
    if intent == VoiceIntent.LINEAGE_LOOKUP:
        return "I can look up lineage for a file name or dataset."
    if intent == VoiceIntent.EDA_SUMMARY:
        return "I can run an automated EDA summary after you confirm the file path."
    if intent == VoiceIntent.DASHBOARD_OPEN:
        return "I can list dashboards or open one by id."
    return "I am not sure how to help with that yet. Say 'help' for options."


def _sanitize_entities(raw: dict[str, Any], text: str) -> dict[str, Any]:
    """Prefer model args, but drop obvious placeholder paths."""
    entities = extract_entities(text)
    file_path = raw.get("file_path")
    if isinstance(file_path, str):
        file_path = file_path.strip()
        if file_path and not re.search(r"(example|placeholder|your[_-]?file)", file_path, re.I):
            if "/" in file_path or file_path.lower().endswith((".csv", ".xlsx", ".xls", ".json", ".parquet")):
                entities["file_path"] = file_path
                entities["file_name"] = file_path.split("/")[-1]
    file_name = raw.get("file_name")
    if isinstance(file_name, str):
        file_name = file_name.strip()
        if file_name and "file_name" not in entities:
            entities["file_name"] = file_name
    dashboard_id = raw.get("dashboard_id")
    if dashboard_id is not None and dashboard_id != "":
        try:
            entities["dashboard_id"] = int(dashboard_id)
        except (TypeError, ValueError):
            pass
    return entities


def _parse_tool_arguments(arguments: Any) -> dict[str, Any]:
    if arguments is None:
        return {}
    if isinstance(arguments, dict):
        return arguments
    if isinstance(arguments, str):
        text = arguments.strip()
        if not text:
            return {}
        try:
            parsed = json.loads(text)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            logger.info("brain tool arguments were not valid JSON")
            return {}
    return {}


def _command_from_tool_call(
    tool_call: dict[str, Any],
    *,
    raw_text: str,
    language: str | None,
    content: str | None,
) -> Optional[ParsedVoiceCommand]:
    function = tool_call.get("function") or {}
    name = (function.get("name") or "").strip()
    intent = ACTION_TO_INTENT.get(name)
    if intent is None:
        logger.info("brain returned unknown tool name=%s", name)
        return None

    args = _parse_tool_arguments(function.get("arguments"))
    entities = _sanitize_entities(args, raw_text)
    message = (content or "").strip() or _default_assistant_message(intent, language)
    if intent == VoiceIntent.HELP:
        message = help_message(language)
    normalized = " ".join(raw_text.strip().lower().split())
    return build_parsed_command(intent, raw_text, normalized, entities, 0.9, message)


def plan_with_sarvam(
    text: str,
    *,
    language: str | None = None,
) -> Optional[ParsedVoiceCommand]:
    """Return a ParsedVoiceCommand from Sarvam tool calling, or None to fall back."""
    if not text or not text.strip():
        return None
    if not sarvam.is_configured():
        return None

    model = os.getenv("SARVAM_CHAT_MODEL", "sarvam-105b")
    user_content = text.strip()
    if language:
        user_content = f"[language_hint={language}]\n{user_content}"

    try:
        payload = sarvam.chat_completions(
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            model=model,
            tools=TOOLS,
            tool_choice="auto",
            temperature=0.2,
            max_tokens=int(os.getenv("SARVAM_CHAT_MAX_TOKENS", "512")),
            reasoning_effort=os.getenv("SARVAM_CHAT_REASONING_EFFORT", "low"),
        )
    except sarvam.SarvamError as exc:
        logger.warning("Sarvam brain failed, falling back to rules: %s", exc)
        return None

    choices = payload.get("choices") or []
    if not choices:
        logger.warning("Sarvam brain returned no choices")
        return None

    message = choices[0].get("message") or {}
    content = message.get("content")
    tool_calls = message.get("tool_calls") or []

    if tool_calls:
        parsed = _command_from_tool_call(
            tool_calls[0],
            raw_text=text,
            language=language,
            content=content if isinstance(content, str) else None,
        )
        if parsed is not None:
            return parsed

    reply = (content or "").strip() if isinstance(content, str) else ""
    normalized = " ".join(text.strip().lower().split())
    if reply:
        return ParsedVoiceCommand(
            intent=VoiceIntent.UNKNOWN,
            confidence=0.55,
            raw_text=text,
            normalized_text=normalized,
            assistant_message=reply,
        )
    return None
