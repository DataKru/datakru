"""Shared Disha intent catalog and entity extraction."""
from __future__ import annotations

import re
from typing import Any

from voice_service.schemas import ParsedVoiceCommand, PlanStep, VoiceIntent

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
            "clean my latest file",
        ],
    },
    VoiceIntent.RUN_PIPELINE: {
        "action_name": "run_pipeline",
        "requires_confirmation": True,
        "required_entities": ["file_path"],
        "examples": ["run pipeline for uploads/orders.csv", "run pipeline on my latest file"],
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
        "examples": ["run eda on uploads/orders.csv", "summarize my latest file"],
    },
    VoiceIntent.DASHBOARD_OPEN: {
        "action_name": "open_dashboard",
        "requires_confirmation": False,
        "required_entities": [],
        "examples": ["show my dashboards", "open dashboard 12"],
    },
    VoiceIntent.LIST_FILES: {
        "action_name": "list_my_files",
        "requires_confirmation": False,
        "required_entities": [],
        "examples": ["what files do I have", "list my uploads"],
    },
    VoiceIntent.LIST_JOBS: {
        "action_name": "list_jobs",
        "requires_confirmation": False,
        "required_entities": [],
        "examples": ["show my jobs", "what jobs are running"],
    },
    VoiceIntent.GET_JOB_STATUS: {
        "action_name": "get_job_status",
        "requires_confirmation": False,
        "required_entities": ["job_id"],
        "examples": ["status of job abc-123"],
    },
    VoiceIntent.RUN_PLAN: {
        "action_name": "run_plan",
        "requires_confirmation": True,
        "required_entities": [],
        "examples": ["clean my latest sales file and tell me what's wrong"],
    },
}

FILE_PATH_PATTERN = re.compile(
    r"(?P<path>(?:/?[\w.\-]+(?:/[\w.\-]+)+\.(?:csv|xlsx|xls|json|parquet)))",
    re.IGNORECASE,
)
FILE_NAME_PATTERN = re.compile(r"(?P<name>[\w.\-]+\.(?:csv|xlsx|xls|json|parquet))", re.IGNORECASE)
DASHBOARD_ID_PATTERN = re.compile(r"dashboard\s+(?P<id>\d+)", re.IGNORECASE)
JOB_ID_PATTERN = re.compile(
    r"(?:job\s+)?(?P<id>[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})",
    re.IGNORECASE,
)
LATEST_FILE_PATTERN = re.compile(
    r"\b(latest|most recent|my file|my files|mera file|mera data|last upload)\b",
    re.IGNORECASE,
)

ACTION_TO_INTENT: dict[str, VoiceIntent] = {
    config["action_name"]: intent for intent, config in INTENT_CATALOG.items()
}
ACTION_TO_INTENT["create_quality_job"] = VoiceIntent.RUN_QUALITY
ACTION_TO_INTENT["create_pipeline_job"] = VoiceIntent.RUN_PIPELINE


def lang_is_hi(language: str | None) -> bool:
    if not language:
        return False
    return language.lower().startswith("hi")


def wants_latest_file(text: str) -> bool:
    return bool(LATEST_FILE_PATTERN.search(text or ""))


def help_message(language: str | None = None) -> str:
    if lang_is_hi(language):
        return (
            "Aap mujhse latest file saaf karne, quality, pipeline, EDA, lineage, ya jobs maang sakte ho. "
            "Path zaroori nahi — 'latest file' kaafi hai."
        )
    return (
        "You can ask me to clean your latest file, run quality, run a pipeline, "
        "summarize EDA, look up lineage, or check jobs. Say 'latest file' if you do not know the path."
    )


def confirm_message(language: str | None = None) -> str:
    if lang_is_hi(language):
        return "Main ready hoon. Plan check karke Confirm dabao — tabhi jobs chalenge."
    return "I am ready. Review the plan and confirm — I will start jobs only after that."


def plan_message(steps: list[PlanStep], language: str | None = None) -> str:
    labels = []
    for index, step in enumerate(steps, 1):
        target = step.entities.get("file_path") or step.entities.get("file_name") or "your latest file"
        labels.append(f"{index}. {step.action_name} on {target}")
    joined = "; ".join(labels)
    if lang_is_hi(language):
        return f"Main ye plan chalaungi: {joined}. Confirm dabao."
    return f"I will run this plan: {joined}. Confirm to start."


def success_message(kind: str, language: str | None = None) -> str:
    hi = {
        "quality": "Quality job start ho gaya. Main status yahin dikhaungi.",
        "pipeline": "Pipeline job start ho gaya.",
        "eda": "EDA summary complete ho gayi.",
        "lineage_ok": "Lineage lookup complete.",
        "lineage_fail": "Lineage lookup fail ho gaya.",
        "dashboard": "Dashboard request complete ho gayi.",
        "files": "Ye aapki recent files hain.",
        "jobs": "Ye aapke recent jobs hain.",
        "job_status": "Job status mil gaya.",
        "plan": "Plan start ho gaya.",
    }
    en = {
        "quality": "Quality job started. I will watch it here.",
        "pipeline": "Pipeline job started.",
        "eda": "EDA summary completed.",
        "lineage_ok": "Lineage lookup completed.",
        "lineage_fail": "Lineage lookup failed.",
        "dashboard": "Dashboard request completed.",
        "files": "Here are your recent files.",
        "jobs": "Here are your recent jobs.",
        "job_status": "Here is the job status.",
        "plan": "Plan started.",
    }
    table = hi if lang_is_hi(language) else en
    return table.get(kind, en.get(kind, "Done."))


def summarize_job(job: dict[str, Any], language: str | None = None) -> str:
    status = (job.get("status") or "").lower()
    job_type = job.get("job_type") or "job"
    summary = job.get("result_summary") or {}
    original = summary.get("original_rows")
    cleaned = summary.get("cleaned_rows")
    if lang_is_hi(language):
        if status == "failed":
            return f"{job_type} fail ho gaya: {job.get('error_message') or 'unknown error'}."
        if original is not None and cleaned is not None:
            removed = int(original) - int(cleaned)
            return (
                f"Quality complete. {original} rows se shuru, {cleaned} rahe, "
                f"{max(removed, 0)} hataaye. Jobs page pe poora report hai."
            )
        if status == "succeeded":
            return f"{job_type} complete ho gaya."
        return f"{job_type} abhi {status or 'running'} hai."
    if status == "failed":
        return f"The {job_type} job failed: {job.get('error_message') or 'unknown error'}."
    if original is not None and cleaned is not None:
        removed = int(original) - int(cleaned)
        return (
            f"Quality finished. Started with {original} rows, kept {cleaned}, "
            f"removed {max(removed, 0)}. Full report is on the jobs page."
        )
    if status == "succeeded":
        return f"The {job_type} job finished."
    return f"The {job_type} job is {status or 'running'}."


def build_parsed_command(
    intent: VoiceIntent,
    raw_text: str,
    normalized_text: str,
    entities: dict[str, Any],
    confidence: float,
    assistant_message: str,
    steps: list[PlanStep] | None = None,
) -> ParsedVoiceCommand:
    config = INTENT_CATALOG[intent]
    required = list(config["required_entities"])
    if "file_path" in required and (entities.get("file_path") or entities.get("use_latest")):
        required = [item for item in required if item != "file_path"]
    if "file_name" in required and (entities.get("file_name") or entities.get("use_latest")):
        required = [item for item in required if item != "file_name"]
    missing_entities = [entity for entity in required if not entities.get(entity)]
    plan_steps = steps or []
    needs_confirm = config["requires_confirmation"] and not missing_entities
    if plan_steps:
        needs_confirm = any(step.requires_confirmation for step in plan_steps) and not missing_entities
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
        steps=plan_steps,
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

    job_match = JOB_ID_PATTERN.search(text)
    if job_match:
        entities["job_id"] = job_match.group("id")

    dataset_match = re.search(r"dataset\s+['\"]?([\w\-./]+)['\"]?", text, re.IGNORECASE)
    if dataset_match:
        entities["dataset_hint"] = dataset_match.group(1)

    if wants_latest_file(text):
        entities["use_latest"] = True

    return entities
