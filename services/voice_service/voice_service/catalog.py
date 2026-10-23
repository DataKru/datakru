"""Shared Disha intent catalog and entity extraction."""
from __future__ import annotations

import re
from typing import Any

from voice_service.schemas import ParsedVoiceCommand, VoiceIntent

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

ACTION_TO_INTENT: dict[str, VoiceIntent] = {
    config["action_name"]: intent for intent, config in INTENT_CATALOG.items()
}


def lang_is_hi(language: str | None) -> bool:
    if not language:
        return False
    return language.lower().startswith("hi")


def help_message(language: str | None = None) -> str:
    if lang_is_hi(language):
        return (
            "Aap mujhse data quality, pipeline, EDA summary, lineage, ya dashboards maang sakte ho. "
            "Path aise do: uploads/sample.csv."
        )
    return (
        "You can ask me to run data quality, run a pipeline, summarize EDA, "
        "look up lineage, or list dashboards. Use a path like uploads/sample.csv."
    )


def confirm_message(language: str | None = None) -> str:
    if lang_is_hi(language):
        return "Main ready hoon. Transcript check karke Confirm dabao — tabhi action chalega."
    return "I am ready to continue. Review the transcript and confirm to run this action."


def success_message(kind: str, language: str | None = None) -> str:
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
    table = hi if lang_is_hi(language) else en
    return table.get(kind, en.get(kind, "Done."))


def build_parsed_command(
    intent: VoiceIntent,
    raw_text: str,
    normalized_text: str,
    entities: dict[str, Any],
    confidence: float,
    assistant_message: str,
) -> ParsedVoiceCommand:
    config = INTENT_CATALOG[intent]
    missing_entities = [entity for entity in config["required_entities"] if not entities.get(entity)]
    needs_confirm = config["requires_confirmation"] and not missing_entities
    return ParsedVoiceCommand(
        intent=intent,
        confidence=confidence,
        raw_text=raw_text,
        normalized_text=normalized_text,
        entities=entities,
        missing_entities=missing_entities,
        requires_confirmation=needs_confirm,
        assistant_message=assistant_message,
        action_name=config["action_name"],
    )


def extract_entities(text: str) -> dict[str, Any]:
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
