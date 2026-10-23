"""LLM planner for Disha tool routing. Fail-soft — callers fall back to rules."""
from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, Optional

from voice_service.catalog import (
    ACTION_TO_INTENT,
    INTENT_CATALOG,
    build_parsed_command,
    extract_entities,
    help_message,
    plan_message,
)
from voice_service.chat_provider import ChatProviderError, complete_chat, default_model, provider_configured, provider_name
from voice_service.schemas import ParsedVoiceCommand, PlanStep, VoiceIntent

logger = logging.getLogger(__name__)

MAX_PLAN_STEPS = 4

SYSTEM_PROMPT = """You are Disha, DataKru's data assistant for a solo operator.
You help via tools:
- show_help
- list_my_files
- list_jobs
- get_job_status (needs job_id)
- run_quality_checks (optional file_path; omit it to use the latest upload)
- run_pipeline (optional file_path)
- run_auto_eda (optional file_path) — analytics / EDA / summarize / profile / analyze
- search_lineage (needs file_name like orders.csv)
- open_dashboard (optional dashboard_id)

Rules:
1. If the user wants more than one action (for example clean + pipeline), call multiple tools in order. Cap at 4.
2. Never invent file paths, job ids, or dashboard ids. If the user says latest / my file, omit file_path.
3. Understand English, Hindi, and Hinglish (including messy speech transcripts).
4. If the request is unrelated to DataKru, call show_help or reply briefly that you only help with files, quality, pipelines, EDA, lineage, jobs, and dashboards.
5. Do not claim you uploaded or ran anything yourself — DataKru runs tools after the user confirms.
6. Speak like a junior analyst, not a job scheduler.
"""

TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "show_help",
            "description": "Explain what Disha can do.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_my_files",
            "description": "List the user's recent uploaded files.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_jobs",
            "description": "List the user's recent DataKru jobs.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_job_status",
            "description": "Get status for one job id.",
            "parameters": {
                "type": "object",
                "properties": {"job_id": {"type": "string"}},
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_quality_checks",
            "description": "Run data quality checks. Omit file_path to use the latest upload.",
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
            "description": "Run the data pipeline. Omit file_path to use the latest upload.",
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
            "description": "Run automated EDA / analytics / profile summary.",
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
    if mode in ("1", "true", "on", "sarvam", "llm", "openai", "openai_compat", "compat", "ollama"):
        return provider_configured()
    return provider_configured()


def brain_status() -> dict[str, Any]:
    mode = (os.getenv("VOICE_BRAIN", "off") or "off").strip().lower()
    name = provider_name()
    return {
        "mode": mode,
        "enabled": brain_enabled(),
        "provider": name if brain_enabled() else "none",
        "model": default_model() if brain_enabled() else os.getenv("SARVAM_CHAT_MODEL", "sarvam-105b"),
        "api_key_configured": provider_configured(),
    }


def _default_assistant_message(intent: VoiceIntent, language: str | None) -> str:
    if intent == VoiceIntent.HELP:
        return help_message(language)
    if intent == VoiceIntent.RUN_QUALITY:
        return "I can run data quality checks after you confirm."
    if intent == VoiceIntent.RUN_PIPELINE:
        return "I can run the pipeline after you confirm."
    if intent == VoiceIntent.LINEAGE_LOOKUP:
        return "I can look up lineage for a file name or dataset."
    if intent == VoiceIntent.EDA_SUMMARY:
        return "I can run an automated EDA summary after you confirm."
    if intent == VoiceIntent.DASHBOARD_OPEN:
        return "I can list dashboards or open one by id."
    if intent == VoiceIntent.LIST_FILES:
        return "I can list your recent files."
    if intent == VoiceIntent.LIST_JOBS:
        return "I can list your recent jobs."
    if intent == VoiceIntent.GET_JOB_STATUS:
        return "I can check a job's status."
    if intent == VoiceIntent.RUN_PLAN:
        return "I can run that plan after you confirm."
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
    job_id = raw.get("job_id")
    if isinstance(job_id, str) and job_id.strip():
        entities["job_id"] = job_id.strip()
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


def _step_from_tool_call(tool_call: dict[str, Any], *, raw_text: str) -> Optional[PlanStep]:
    function = tool_call.get("function") or {}
    name = (function.get("name") or "").strip()
    intent = ACTION_TO_INTENT.get(name)
    if intent is None:
        logger.info("brain returned unknown tool name=%s", name)
        return None
    args = _parse_tool_arguments(function.get("arguments"))
    entities = _sanitize_entities(args, raw_text)
    config = INTENT_CATALOG[intent]
    return PlanStep(
        intent=intent,
        action_name=config["action_name"],
        entities=entities,
        requires_confirmation=config["requires_confirmation"],
    )


def _command_from_tool_call(
    tool_call: dict[str, Any],
    *,
    raw_text: str,
    language: str | None,
    content: str | None,
) -> Optional[ParsedVoiceCommand]:
    step = _step_from_tool_call(tool_call, raw_text=raw_text)
    if step is None:
        return None
    message = (content or "").strip() or _default_assistant_message(step.intent, language)
    if step.intent == VoiceIntent.HELP:
        message = help_message(language)
    normalized = " ".join(raw_text.strip().lower().split())
    return build_parsed_command(
        step.intent,
        raw_text,
        normalized,
        step.entities,
        0.9,
        message,
        steps=[step],
    )


def _command_from_steps(
    steps: list[PlanStep],
    *,
    raw_text: str,
    language: str | None,
    content: str | None,
) -> Optional[ParsedVoiceCommand]:
    if not steps:
        return None
    if len(steps) == 1:
        return _command_from_tool_call(
            {"function": {"name": steps[0].action_name, "arguments": json.dumps(steps[0].entities)}},
            raw_text=raw_text,
            language=language,
            content=content,
        )
    entities: dict[str, Any] = {}
    for step in steps:
        entities.update(step.entities)
    message = (content or "").strip() or plan_message(steps, language)
    normalized = " ".join(raw_text.strip().lower().split())
    return build_parsed_command(
        VoiceIntent.RUN_PLAN,
        raw_text,
        normalized,
        entities,
        0.9,
        message,
        steps=steps,
    )


def plan_with_sarvam(
    text: str,
    *,
    language: str | None = None,
    history: Optional[list[dict[str, str]]] = None,
    files_hint: Optional[list[dict[str, Any]]] = None,
) -> Optional[ParsedVoiceCommand]:
    """Return a ParsedVoiceCommand from tool calling, or None to fall back."""
    if not text or not text.strip():
        return None
    if not brain_enabled():
        return None

    user_content = text.strip()
    if language:
        user_content = f"[language_hint={language}]\n{user_content}"
    if files_hint:
        names = []
        for item in files_hint[:8]:
            path = item.get("path") or item.get("name")
            if path:
                names.append(str(path))
        if names:
            user_content += "\n[recent_files=" + ", ".join(names) + "]"

    messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    for turn in (history or [])[-8:]:
        role = turn.get("role")
        content = turn.get("content")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": user_content})

    try:
        payload = complete_chat(
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            temperature=0.2,
            max_tokens=int(os.getenv("SARVAM_CHAT_MAX_TOKENS", os.getenv("BRAIN_MAX_TOKENS", "512"))),
        )
    except ChatProviderError as exc:
        logger.warning("brain provider failed, falling back to rules: %s", exc)
        return None

    choices = payload.get("choices") or []
    if not choices:
        logger.warning("brain returned no choices")
        return None

    message = choices[0].get("message") or {}
    content = message.get("content")
    tool_calls = message.get("tool_calls") or []

    if tool_calls:
        steps: list[PlanStep] = []
        for tool_call in tool_calls[:MAX_PLAN_STEPS]:
            step = _step_from_tool_call(tool_call, raw_text=text)
            if step is not None:
                steps.append(step)
        parsed = _command_from_steps(
            steps,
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


plan_with_brain = plan_with_sarvam
