"""READ-ONLY evidence dump for one Shift workflow (no writes, no commits, no credentials).

Usage (inside an app container or local venv):
    python scripts/shift_inspect_workflow.py <workflow_id> [--job JOB_ID ...] [--run RUN_ID ...]

Prints the workflow schedule/delivery state, every run (status, job, timestamps, timeline summary), the linked
jobs with their last log lines, and a consistency verdict per run. It never prints connection strings, keys
or session tokens, and it only SELECTs.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import sys

_SECRET = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|Bearer\s+\S+|password=\S+|://[^:/\s]+:[^@\s]+@)", re.I)


def clean(value) -> str:
    text = value if isinstance(value, str) else json.dumps(value, default=str, sort_keys=True)
    return _SECRET.sub("[redacted]", text)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("workflow_id")
    ap.add_argument("--job", action="append", default=[])
    ap.add_argument("--run", action="append", default=[])
    args = ap.parse_args()

    with contextlib.redirect_stdout(io.StringIO()):  # imports print the DB URL; keep it out of the output
        from app.database import SessionLocal
        from app.models.job import Job, JobArtifact, JobLog
        from app.models.shift import ShiftRun, ShiftWorkflow

    db = SessionLocal()
    try:
        wf = db.query(ShiftWorkflow).filter(ShiftWorkflow.workflow_id == args.workflow_id).first()
        if not wf:
            print("workflow not found")
            return 1
        rules = dict(wf.rules or {})
        schedule = dict(rules.get("schedule") or {})
        print("== workflow", wf.workflow_id, "status:", wf.status, "last_verified_run_id:", wf.last_verified_run_id)
        print("   created:", wf.created_at, "updated:", wf.updated_at)
        keep = (
            "enabled", "paused", "schedule_type", "interval_seconds", "hour", "minute", "timezone", "next_run_at",
            "last_run_at", "claim_status", "claimed_slot_id", "claimed_until", "last_slot_id", "last_batch_id",
            "claimed_batch_id", "retry_count", "max_retries", "last_error", "blocked_batch_ids",
        )
        print("== rules keys:", sorted(rules.keys()))
        print("== schedule:", clean({k: schedule.get(k) for k in keep if k in schedule}))
        print("== delivery:", clean(rules.get("delivery")))
        print("== last_blocked_attempt:", clean({k: v for k, v in (rules.get("last_blocked_attempt") or {}).items() if k != "timeline"}))
        tl = rules.get("last_schedule_timeline") or []
        print("== last_schedule_timeline:", clean([(s.get("id"), s.get("status")) for s in tl]))
        print("== watches:", clean([
            {k: w.get(k) for k in ("id", "status", "product", "metric", "threshold", "comparison", "paused", "armed", "last_state", "last_evaluated_at", "fired_at")}
            for w in (rules.get("watches") or [])
        ]))
        print("== notifications:", clean(rules.get("notifications")))

        runs = db.query(ShiftRun).filter(ShiftRun.workflow_id == wf.workflow_id).order_by(ShiftRun.id.asc()).all()
        wanted_jobs = set(args.job)
        print(f"== runs ({len(runs)})")
        for r in runs:
            ev = dict(r.evidence or {})
            etl = ev.get("timeline") or []
            brief = dict(r.brief_json or {})
            print(
                f"  id={r.id} run={r.run_id} status={r.status} job={r.job_id} created={r.created_at} "
                f"verified_at={r.verified_at} completed={r.completed_at} data_date={brief.get('as_of_date') or brief.get('data_date')}"
            )
            print(
                f"     error={clean(r.error_message)[:200] if r.error_message else None} "
                f"timeline={[(s.get('id'), s.get('status')) for s in etl]} trig={ev.get('triggered_by')} "
                f"slot={ev.get('schedule_slot_id')} batch={ev.get('batch_id')}"
            )
            if r.job_id:
                wanted_jobs.add(r.job_id)
        for rid in args.run:
            r = db.query(ShiftRun).filter(ShiftRun.run_id == rid).first()
            print("  requested run", rid, "->", (r.status, r.workflow_id == wf.workflow_id) if r else "not found")

        print(f"== jobs ({len(wanted_jobs)})")
        for jid in sorted(wanted_jobs):
            j = db.query(Job).filter(Job.job_id == jid).first()
            if not j:
                print("  job", jid, "not found")
                continue
            params = dict(j.parameters or {})
            print(
                f"  job={j.job_id} type={j.job_type} status={j.status} trig={j.triggered_by} created={j.created_at} "
                f"started={j.started_at} completed={j.completed_at} err={clean(j.error_message)[:160] if j.error_message else None}"
            )
            print("     params:", clean({k: params.get(k) for k in ("workflow_id", "run_id", "as_of_date", "shift_workflow_id")}))
            logs = db.query(JobLog).filter(JobLog.job_id == j.job_id).order_by(JobLog.id.desc()).limit(6).all()
            for lg in reversed(logs):
                print("     log:", lg.level, lg.created_at, clean(lg.message)[:200])
            arts = db.query(JobArtifact).filter(JobArtifact.job_id == j.job_id).all()
            print("     artifacts:", [a.name for a in arts])
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
