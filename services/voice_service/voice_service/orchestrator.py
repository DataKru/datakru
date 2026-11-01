import asyncio
import logging
import os
import time
from http.cookies import SimpleCookie
from typing import Any, Optional

import httpx

from voice_service.brain import brain_enabled, plan_with_sarvam
from voice_service.catalog import (
    INTENT_CATALOG,
    build_parsed_command,
    confirm_message,
    extract_entities,
    help_message,
    plan_message,
    success_message,
    summarize_job,
    wants_latest_file,
)
from voice_service.monolith_client import MonolithClient
from voice_service.schemas import ParsedVoiceCommand, PlanStep, VoiceActionResult, VoiceIntent
from voice_service import session_store

logger = logging.getLogger(__name__)

JOB_POLL_SECONDS = float(os.getenv("VOICE_JOB_POLL_SECONDS", "20"))
JOB_POLL_INTERVAL = float(os.getenv("VOICE_JOB_POLL_INTERVAL", "2"))
MAX_PLAN_STEPS = 4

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


def _quality_step(text: str, normalized: str, entities: dict[str, Any]) -> PlanStep:
    parsed = build_parsed_command(
        VoiceIntent.RUN_QUALITY,
        text,
        normalized,
        entities,
        0.78,
        "I can run data quality checks after you confirm.",
    )
    return PlanStep(
        intent=parsed.intent,
        action_name=parsed.action_name,
        entities=parsed.entities,
        requires_confirmation=True,
    )


def _pipeline_step(text: str, normalized: str, entities: dict[str, Any]) -> PlanStep:
    parsed = build_parsed_command(
        VoiceIntent.RUN_PIPELINE,
        text,
        normalized,
        entities,
        0.76,
        "I can run the pipeline after you confirm.",
    )
    return PlanStep(
        intent=parsed.intent,
        action_name=parsed.action_name,
        entities=parsed.entities,
        requires_confirmation=True,
    )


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
    if any(k in normalized for k in ("my files", "list files", "recent files", "what files")):
        return build_parsed_command(
            VoiceIntent.LIST_FILES, text, normalized, entities, 0.85, "I can list your recent files."
        )
    if "job status" in normalized or ("status" in normalized and "job" in normalized):
        return build_parsed_command(
            VoiceIntent.GET_JOB_STATUS, text, normalized, entities, 0.82, "I can check a job's status."
        )
    if any(k in normalized for k in ("my jobs", "list jobs", "show jobs", "recent jobs")):
        return build_parsed_command(
            VoiceIntent.LIST_JOBS, text, normalized, entities, 0.84, "I can list your recent jobs."
        )

    wants_quality = "quality" in normalized or "data quality" in normalized or "clean" in normalized
    wants_pipeline = "pipeline" in normalized
    if wants_quality and wants_pipeline:
        steps = [_quality_step(text, normalized, entities), _pipeline_step(text, normalized, entities)]
        return build_parsed_command(
            VoiceIntent.RUN_PLAN,
            text,
            normalized,
            entities,
            0.8,
            plan_message(steps),
            steps=steps,
        )
    if wants_quality:
        return build_parsed_command(
            VoiceIntent.RUN_QUALITY,
            text,
            normalized,
            entities,
            0.78,
            "I can run data quality checks after you confirm.",
        )
    if wants_pipeline:
        return build_parsed_command(
            VoiceIntent.RUN_PIPELINE,
            text,
            normalized,
            entities,
            0.76,
            "I can run the pipeline after you confirm.",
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
        for term in (
            "eda",
            "exploratory",
            "summarize",
            "summarise",
            "summary",
            "analytic",
            "analyze",
            "analyse",
            "profile",
        )
    ):
        return build_parsed_command(
            VoiceIntent.EDA_SUMMARY,
            text,
            normalized,
            entities,
            0.74,
            "I can run an automated EDA summary after you confirm.",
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


def resolve_command(
    text: str,
    *,
    language: str | None = None,
    history: Optional[list[dict[str, str]]] = None,
    files_hint: Optional[list[dict[str, Any]]] = None,
) -> tuple[ParsedVoiceCommand, str]:
    if brain_enabled():
        planned = plan_with_sarvam(text, language=language, history=history, files_hint=files_hint)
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
        parsed.requires_confirmation if requires_confirmation is None else requires_confirmation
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


def _plan_steps(parsed: ParsedVoiceCommand) -> list[PlanStep]:
    if parsed.steps:
        return list(parsed.steps)[:MAX_PLAN_STEPS]
    if parsed.intent in (VoiceIntent.UNKNOWN, VoiceIntent.HELP):
        return []
    return [
        PlanStep(
            intent=parsed.intent,
            action_name=parsed.action_name,
            entities=parsed.entities,
            requires_confirmation=parsed.requires_confirmation,
        )
    ]


def _pick_latest_path(files: list[dict[str, Any]]) -> Optional[str]:
    if not files:
        return None
    return files[0].get("path") or files[0].get("name")


def apply_file_context(parsed: ParsedVoiceCommand, files: list[dict[str, Any]]) -> ParsedVoiceCommand:
    latest = _pick_latest_path(files)
    if not latest:
        return parsed
    entities = dict(parsed.entities)
    steps = []
    changed = False
    for step in _plan_steps(parsed) or [None]:
        if step is None:
            break
        step_entities = dict(step.entities)
        if not step_entities.get("file_path") and (
            entities.get("use_latest") or parsed.entities.get("use_latest") or len(files) == 1
        ):
            if step.intent in (
                VoiceIntent.RUN_QUALITY,
                VoiceIntent.RUN_PIPELINE,
                VoiceIntent.EDA_SUMMARY,
            ):
                step_entities["file_path"] = latest
                step_entities["file_name"] = str(latest).split("/")[-1]
                changed = True
        if step.intent == VoiceIntent.LINEAGE_LOOKUP and not step_entities.get("file_name"):
            step_entities["file_name"] = str(latest).split("/")[-1]
            changed = True
        steps.append(
            PlanStep(
                intent=step.intent,
                action_name=step.action_name,
                entities=step_entities,
                requires_confirmation=step.requires_confirmation,
            )
        )
    if not changed and not entities.get("use_latest"):
        return parsed
    if not entities.get("file_path") and (entities.get("use_latest") or len(files) == 1):
        entities["file_path"] = latest
        entities["file_name"] = str(latest).split("/")[-1]
    rebuilt = build_parsed_command(
        parsed.intent,
        parsed.raw_text,
        parsed.normalized_text,
        entities,
        parsed.confidence,
        parsed.assistant_message,
        steps=steps if parsed.steps or len(steps) > 1 else steps,
    )
    return rebuilt


async def _safe_recent_files(client: MonolithClient, request_id: str) -> list[dict[str, Any]]:
    previous = client.timeout
    client.timeout = float(os.getenv("VOICE_FILES_TIMEOUT_SECONDS", "3"))
    try:
        payload = await client.list_recent_files(request_id)
        files = payload.get("files") if isinstance(payload, dict) else None
        if isinstance(files, list):
            return [item for item in files if isinstance(item, dict)]
    except Exception as exc:
        logger.info("recent files lookup failed: %s", exc)
    finally:
        client.timeout = previous
    return []


async def _poll_job(client: MonolithClient, job_id: str, request_id: str) -> dict[str, Any]:
    deadline = time.monotonic() + JOB_POLL_SECONDS
    latest: dict[str, Any] = {"job_id": job_id, "status": "pending"}
    while time.monotonic() < deadline:
        latest = await client.get_job(job_id, request_id)
        status = (latest.get("status") or "").lower()
        if status in ("succeeded", "failed", "cancelled"):
            return latest
        await asyncio.sleep(JOB_POLL_INTERVAL)
    return latest


def _job_link(job: dict[str, Any]) -> str:
    job_id = job.get("job_id") or ""
    return f"/tools/jobs?job_id={job_id}" if job_id else "/tools/jobs"


async def _execute_step(
    client: MonolithClient,
    step: PlanStep,
    *,
    request_id: str,
) -> dict[str, Any]:
    if step.intent == VoiceIntent.RUN_QUALITY:
        job = await client.create_job(
            "quality",
            {"file_path": step.entities["file_path"]},
            request_id,
        )
        watched = await _poll_job(client, job["job_id"], request_id)
        return {"kind": "job", "job": watched, "poll": (watched.get("status") or "") in ("pending", "running")}
    if step.intent == VoiceIntent.RUN_PIPELINE:
        job = await client.create_job(
            "pipeline",
            {"file_path": step.entities["file_path"]},
            request_id,
        )
        watched = await _poll_job(client, job["job_id"], request_id)
        return {"kind": "job", "job": watched, "poll": (watched.get("status") or "") in ("pending", "running")}
    if step.intent == VoiceIntent.EDA_SUMMARY:
        payload = await client.run_auto_eda(step.entities["file_path"], request_id)
        return {"kind": "sync", "payload": payload}
    if step.intent == VoiceIntent.LINEAGE_LOOKUP:
        key = step.entities.get("file_name") or step.entities.get("dataset_hint")
        payload = await client.search_lineage(key, request_id)
        return {"kind": "sync", "payload": payload}
    if step.intent == VoiceIntent.DASHBOARD_OPEN:
        if step.entities.get("dashboard_id"):
            payload = await client.get_dashboard_embed_url(step.entities["dashboard_id"], request_id)
        else:
            payload = await client.list_dashboards(request_id)
        return {"kind": "sync", "payload": payload}
    if step.intent == VoiceIntent.LIST_FILES:
        payload = await client.list_recent_files(request_id)
        return {"kind": "sync", "payload": payload}
    if step.intent == VoiceIntent.LIST_JOBS:
        payload = await client.list_jobs(request_id)
        return {"kind": "sync", "payload": payload}
    if step.intent == VoiceIntent.GET_JOB_STATUS:
        payload = await client.get_job(step.entities["job_id"], request_id)
        return {"kind": "job", "job": payload, "poll": False}
    raise ValueError(f"unsupported step {step.intent}")


async def execute_parsed_command(
    parsed: ParsedVoiceCommand,
    *,
    cookie_header: str | None,
    confirm: bool,
    request_id: str,
    language: str | None = None,
    engine: str = "rules",
    resume: bool = False,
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
                "Try 'latest file' or a path like uploads/sample.csv."
            ),
            request_id=request_id,
            language=language,
            error="missing_entities",
            data={"examples": INTENT_CATALOG.get(parsed.intent, {}).get("examples", [])},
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

    steps = _plan_steps(parsed)
    needs_confirm = any(step.requires_confirmation for step in steps)
    if needs_confirm and not confirm:
        preview_message = parsed.assistant_message or plan_message(steps, language) or confirm_message(language)
        session_store.set_pending_plan(
            cookie_header,
            {
                "steps": [step.model_dump() for step in steps],
                "cursor": 0,
                "raw_text": parsed.raw_text,
            },
        )
        return _build_result(
            parsed,
            ok=True,
            message=preview_message,
            request_id=request_id,
            language=language,
            data={
                "preview_action": parsed.action_name,
                "target": parsed.entities,
                "plan": [step.model_dump() for step in steps],
                "confirmation_prompt": parsed.assistant_message,
            },
            engine=engine,
            requires_confirmation=True,
        )

    client = MonolithClient(cookie_header=cookie_header)
    start_at = 0
    if resume:
        pending = session_store.get_pending_plan(cookie_header) or {}
        start_at = int(pending.get("cursor") or 0)
        stored_steps = pending.get("steps") or []
        if stored_steps:
            steps = [PlanStep.model_validate(item) for item in stored_steps]

    jobs: list[dict[str, Any]] = []
    last_payload: dict[str, Any] = {}
    messages: list[str] = []
    try:
        index = start_at
        while index < len(steps):
            step = steps[index]
            if step.intent in (VoiceIntent.RUN_QUALITY, VoiceIntent.RUN_PIPELINE, VoiceIntent.EDA_SUMMARY):
                if not step.entities.get("file_path"):
                    return _build_result(
                        parsed,
                        ok=False,
                        message="Upload a CSV first, then ask me to use your latest file.",
                        request_id=request_id,
                        language=language,
                        error="missing_entities",
                        engine=engine,
                        requires_confirmation=False,
                    )
            outcome = await _execute_step(client, step, request_id=request_id)
            if outcome.get("kind") == "job":
                job = outcome["job"]
                jobs.append(job)
                messages.append(summarize_job(job, language))
                status = (job.get("status") or "").lower()
                if outcome.get("poll") or status in ("pending", "running"):
                    session_store.set_pending_plan(
                        cookie_header,
                        {
                            "steps": [item.model_dump() for item in steps],
                            "cursor": index,
                            "raw_text": parsed.raw_text,
                            "job_id": job.get("job_id"),
                        },
                    )
                    return _build_result(
                        parsed,
                        ok=True,
                        message=messages[-1],
                        request_id=request_id,
                        language=language,
                        data={
                            "jobs": jobs,
                            "plan": [item.model_dump() for item in steps],
                            "poll": True,
                            "continue_plan": index + 1 < len(steps) or status in ("pending", "running"),
                            "job_url": _job_link(job),
                        },
                        engine=engine,
                        requires_confirmation=False,
                    )
                if status == "failed":
                    session_store.set_pending_plan(cookie_header, None)
                    return _build_result(
                        parsed,
                        ok=False,
                        message=messages[-1],
                        request_id=request_id,
                        language=language,
                        error="action_failed",
                        data={"jobs": jobs, "job_url": _job_link(job)},
                        engine=engine,
                        requires_confirmation=False,
                    )
            else:
                last_payload = outcome.get("payload") or {}
                kind_map = {
                    VoiceIntent.EDA_SUMMARY: "eda",
                    VoiceIntent.LINEAGE_LOOKUP: "lineage_ok" if "error" not in last_payload else "lineage_fail",
                    VoiceIntent.DASHBOARD_OPEN: "dashboard",
                    VoiceIntent.LIST_FILES: "files",
                    VoiceIntent.LIST_JOBS: "jobs",
                }
                messages.append(success_message(kind_map.get(step.intent, "plan"), language))
            index += 1

        session_store.set_pending_plan(cookie_header, None)
        kind = "plan" if len(steps) > 1 else (
            "quality" if parsed.intent == VoiceIntent.RUN_QUALITY else
            "pipeline" if parsed.intent == VoiceIntent.RUN_PIPELINE else
            "eda" if parsed.intent == VoiceIntent.EDA_SUMMARY else
            "files" if parsed.intent == VoiceIntent.LIST_FILES else
            "jobs" if parsed.intent == VoiceIntent.LIST_JOBS else
            "job_status" if parsed.intent == VoiceIntent.GET_JOB_STATUS else
            "lineage_ok" if parsed.intent == VoiceIntent.LINEAGE_LOOKUP else
            "dashboard" if parsed.intent == VoiceIntent.DASHBOARD_OPEN else "plan"
        )
        data: dict[str, Any] = dict(last_payload)
        if jobs:
            data["jobs"] = jobs
            data["job_url"] = _job_link(jobs[-1])
            data["poll"] = False
        return _build_result(
            parsed,
            ok=True,
            message=" ".join(messages) if messages else success_message(kind, language),
            request_id=request_id,
            language=language,
            data=data,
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


async def process_transcript(
    text: str,
    *,
    cookie_header: str | None,
    confirm: bool = False,
    resume: bool = False,
    request_id: str = "voice-request",
    language: str | None = None,
) -> VoiceActionResult:
    history = session_store.recent_messages(cookie_header)
    files: list[dict[str, Any]] = []
    needs_files = wants_latest_file(text) or brain_enabled()
    if has_session_cookie(cookie_header) and needs_files:
        client = MonolithClient(cookie_header=cookie_header)
        files = await _safe_recent_files(client, request_id)

    if resume and confirm:
        pending = session_store.get_pending_plan(cookie_header)
        if pending and pending.get("steps"):
            steps = [PlanStep.model_validate(item) for item in pending["steps"]]
            parsed = build_parsed_command(
                VoiceIntent.RUN_PLAN if len(steps) > 1 else steps[0].intent,
                pending.get("raw_text") or text,
                " ".join((pending.get("raw_text") or text).strip().lower().split()),
                steps[0].entities if steps else {},
                0.9,
                plan_message(steps, language) if len(steps) > 1 else "",
                steps=steps,
            )
            parsed = apply_file_context(parsed, files)
            result = await execute_parsed_command(
                parsed,
                cookie_header=cookie_header,
                confirm=True,
                resume=True,
                request_id=request_id,
                language=language,
                engine="resume",
            )
            session_store.append_turn(cookie_header, "assistant", result.message)
            return result

    parsed, engine = resolve_command(text, language=language, history=history, files_hint=files)
    parsed = apply_file_context(parsed, files)
    session_store.append_turn(cookie_header, "user", text)
    result = await execute_parsed_command(
        parsed,
        cookie_header=cookie_header,
        confirm=confirm,
        request_id=request_id,
        language=language,
        engine=engine,
        resume=resume,
    )
    session_store.append_turn(cookie_header, "assistant", result.message)
    return result
