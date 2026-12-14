"""Permission-checked Shift tools used by the API and planner."""

from __future__ import annotations

import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
from fastapi import BackgroundTasks
from sqlalchemy.orm import Session

from app.models.shift import ShiftRun, ShiftWorkflow
from app.schemas.shift import (
    MappingConfirm,
    ProposeMappingsResponse,
)
from app.services.job_queue import schedule_job
from app.services.job_runner import run_job_by_id, validate_job_parameters
from app.services.job_service import JobService
from app.services.pipeline_executor import _load_dataframe
from app.services.shift.dates import (
    SAMPLE_AS_OF_DATE,
    infer_as_of_from_inventory,
    lookback_bounds,
    validate_inventory_snapshot_date,
    validate_sales_coverage,
)
from app.services.shift.mapping_proposer import (
    mapping_dict_from_proposals,
    propose_sales_and_inventory_mappings,
    validate_confirmed_mapping,
)
from app.services.shift import runs as shift_runs
from app.services.shift.artifacts import artifact_status
from app.services.shift.planner import build_stockout_plan, interpret_goal
from app.services.shift.quality_summary import summarize_quality
from app.services.shift.stockout_executor import _cross_match_report, _quality_report
from app.utils.user_paths import (
    UserPathError,
    ensure_user_upload_dir,
    relative_to_cwd,
    resolve_user_upload,
    user_upload_dir,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
DEMO_SHIFT_DIR = REPO_ROOT / "static" / "demo" / "shift"
FIXTURE_SHIFT_DIR = REPO_ROOT / "tests" / "fixtures" / "shift"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_workflow_for_user(db: Session, workflow_id: str, user_id: int) -> Optional[ShiftWorkflow]:
    return (
        db.query(ShiftWorkflow)
        .filter(ShiftWorkflow.workflow_id == workflow_id, ShiftWorkflow.user_id == user_id)
        .first()
    )


def get_run_for_user(db: Session, run_id: str, user_id: int) -> Optional[ShiftRun]:
    return db.query(ShiftRun).filter(ShiftRun.run_id == run_id, ShiftRun.user_id == user_id).first()


def list_datasets(user_id: int) -> List[Dict[str, Any]]:
    upload_dir = user_upload_dir(user_id)
    if not os.path.isdir(upload_dir):
        return []
    files = []
    for name in sorted(os.listdir(upload_dir)):
        path = os.path.join(upload_dir, name)
        if not os.path.isfile(path):
            continue
        if not name.lower().endswith((".csv", ".xlsx", ".xls", ".parquet", ".json")):
            continue
        files.append(
            {
                "name": name,
                "path": relative_to_cwd(path),
                "size": os.path.getsize(path),
                "mtime": os.path.getmtime(path),
            }
        )
    files.sort(key=lambda f: f["mtime"], reverse=True)
    return files


def ensure_workflow_inbox(user_id: int, workflow_id: str) -> Dict[str, str]:
    """Approved continuous input path: uploads/user_{id}/shift_inbox/{workflow_id}/."""
    inbox_abs = os.path.join(ensure_user_upload_dir(user_id), "shift_inbox", workflow_id)
    batches_abs = os.path.join(inbox_abs, "batches")
    os.makedirs(batches_abs, exist_ok=True)
    readme = os.path.join(inbox_abs, "README.txt")
    if not os.path.isfile(readme):
        with open(readme, "w", encoding="utf-8") as fh:
            fh.write(
                "Deliver sales+inventory together via Shift UI (immutable batch folders).\n"
                "Legacy drop: sales.csv + inventory.csv still accepted as one batch.\n"
            )
    return {
        "inbox_abs": inbox_abs,
        "inbox_rel": relative_to_cwd(inbox_abs),
        "batches_abs": batches_abs,
        "batches_rel": relative_to_cwd(batches_abs),
    }


def _batch_meta_path(batch_dir: str) -> str:
    return os.path.join(batch_dir, "meta.json")


def _read_batch_meta(batch_dir: str) -> Dict[str, Any]:
    path = _batch_meta_path(batch_dir)
    if not os.path.isfile(path):
        return {}
    try:
        import json as _json

        with open(path, encoding="utf-8") as fh:
            return _json.load(fh) or {}
    except Exception:
        return {}


def _write_batch_meta(batch_dir: str, meta: Dict[str, Any]) -> None:
    import json as _json

    path = _batch_meta_path(batch_dir)
    with open(path, "w", encoding="utf-8") as fh:
        _json.dump(meta, fh, indent=2)


def _list_batch_dirs(batches_abs: str) -> List[str]:
    if not os.path.isdir(batches_abs):
        return []
    dirs = []
    for name in os.listdir(batches_abs):
        path = os.path.join(batches_abs, name)
        if os.path.isdir(path) and not name.startswith("."):
            dirs.append(path)
    dirs.sort(key=lambda p: os.path.basename(p))
    return dirs


def _legacy_pair_to_batch(inbox_abs: str, batches_abs: str) -> Optional[str]:
    """Promote legacy sales.csv+inventory.csv into an immutable batch once."""
    sales = os.path.join(inbox_abs, "sales.csv")
    inv = os.path.join(inbox_abs, "inventory.csv")
    if not (os.path.isfile(sales) and os.path.isfile(inv)):
        return None
    batch_id = f"legacy_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:8]}"
    batch_dir = os.path.join(batches_abs, batch_id)
    os.makedirs(batch_dir, exist_ok=True)
    os.replace(sales, os.path.join(batch_dir, "sales.csv"))
    os.replace(inv, os.path.join(batch_dir, "inventory.csv"))
    meta = {
        "batch_id": batch_id,
        "status": "ready",
        "source": "legacy_drop",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "sales_file": "sales.csv",
        "inventory_file": "inventory.csv",
    }
    _write_batch_meta(batch_dir, meta)
    ready = os.path.join(inbox_abs, ".delivery_ready")
    if os.path.isfile(ready):
        try:
            os.remove(ready)
        except OSError:
            pass
    return batch_id


def discover_inbox_inputs(
    user_id: int,
    workflow_id: str,
    schedule: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Claim the oldest ready immutable batch (or continue a claimed batch).

    Mid-run deliveries create new ready batches and never replace the claimed pair.
    Malformed batches stay blocked and are not reclaimed.
    """
    schedule = schedule or {}
    inbox = ensure_workflow_inbox(user_id, workflow_id)
    inbox_abs = inbox["inbox_abs"]
    batches_abs = inbox["batches_abs"]
    _legacy_pair_to_batch(inbox_abs, batches_abs)

    claimed_id = schedule.get("claimed_batch_id")
    if claimed_id:
        claimed_dir = os.path.join(batches_abs, claimed_id)
        meta = _read_batch_meta(claimed_dir)
        sales_abs = os.path.join(claimed_dir, "sales.csv")
        inv_abs = os.path.join(claimed_dir, "inventory.csv")
        if meta.get("status") in ("claimed", "ready", "processing") and os.path.isfile(sales_abs) and os.path.isfile(inv_abs):
            if meta.get("status") != "claimed":
                meta["status"] = "claimed"
                meta["claimed_at"] = datetime.now(timezone.utc).isoformat()
                _write_batch_meta(claimed_dir, meta)
            return {
                "sales_path": relative_to_cwd(sales_abs),
                "inventory_path": relative_to_cwd(inv_abs),
                "blocked": None,
                "inbox_rel": inbox["inbox_rel"],
                "batch_id": claimed_id,
                "consumed": [f"batches/{claimed_id}/sales.csv", f"batches/{claimed_id}/inventory.csv"],
                "message": f"Using claimed batch {claimed_id}",
            }

    blocked_ids = set(schedule.get("blocked_batch_ids") or [])
    for batch_dir in _list_batch_dirs(batches_abs):
        meta = _read_batch_meta(batch_dir)
        batch_id = meta.get("batch_id") or os.path.basename(batch_dir)
        status = meta.get("status") or "ready"
        if batch_id in blocked_ids or status in ("blocked", "processed", "claimed", "processing"):
            continue
        sales_abs = os.path.join(batch_dir, "sales.csv")
        inv_abs = os.path.join(batch_dir, "inventory.csv")
        if not (os.path.isfile(sales_abs) and os.path.isfile(inv_abs)):
            continue
        meta["status"] = "claimed"
        meta["claimed_at"] = datetime.now(timezone.utc).isoformat()
        meta["batch_id"] = batch_id
        _write_batch_meta(batch_dir, meta)
        return {
            "sales_path": relative_to_cwd(sales_abs),
            "inventory_path": relative_to_cwd(inv_abs),
            "blocked": None,
            "inbox_rel": inbox["inbox_rel"],
            "batch_id": batch_id,
            "consumed": [f"batches/{batch_id}/sales.csv", f"batches/{batch_id}/inventory.csv"],
            "message": f"Claimed ready batch {batch_id}",
        }

    if schedule.get("require_fresh_inbox"):
        return {
            "blocked": (
                f"Inbox missing a ready sales+inventory batch for workflow {workflow_id}. "
                f"Deliver both files together into {inbox['inbox_rel']}."
            ),
            "inbox_rel": inbox["inbox_rel"],
        }
    return {
        "sales_path": None,
        "inventory_path": None,
        "blocked": (
            f"No ready batch in {inbox['inbox_rel']}. "
            "Last verified brief is preserved until valid files arrive."
        ),
        "inbox_rel": inbox["inbox_rel"],
        "message": "Waiting for inbox batch",
    }


def mark_inbox_consumed(
    user_id: int,
    workflow_id: str,
    filenames: Optional[List[str]] = None,
    *,
    batch_id: Optional[str] = None,
) -> None:
    inbox = ensure_workflow_inbox(user_id, workflow_id)
    if batch_id:
        batch_dir = os.path.join(inbox["batches_abs"], batch_id)
        meta = _read_batch_meta(batch_dir)
        meta["status"] = "processed"
        meta["processed_at"] = datetime.now(timezone.utc).isoformat()
        meta["batch_id"] = batch_id
        _write_batch_meta(batch_dir, meta)
        return
    # Legacy filename move
    processed = os.path.join(inbox["inbox_abs"], "processed")
    os.makedirs(processed, exist_ok=True)
    for name in filenames or []:
        src = os.path.join(inbox["inbox_abs"], name)
        if not os.path.isfile(src):
            continue
        dest = os.path.join(processed, f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}_{os.path.basename(name)}")
        try:
            shutil.move(src, dest)
        except Exception:
            logger = __import__("logging").getLogger(__name__)
            logger.debug("Could not move consumed inbox file %s", src, exc_info=True)


def mark_batch_blocked(user_id: int, workflow_id: str, batch_id: str, reason: str) -> None:
    inbox = ensure_workflow_inbox(user_id, workflow_id)
    batch_dir = os.path.join(inbox["batches_abs"], batch_id)
    meta = _read_batch_meta(batch_dir)
    meta["status"] = "blocked"
    meta["blocked_at"] = datetime.now(timezone.utc).isoformat()
    meta["blocked_reason"] = reason
    meta["batch_id"] = batch_id
    _write_batch_meta(batch_dir, meta)


def deliver_inbox_pair(
    db: Session,
    user_id: int,
    workflow: ShiftWorkflow,
    *,
    sales_abs: str,
    inventory_abs: str,
    source: str = "upload",
) -> Dict[str, Any]:
    """
    Stage sales+inventory, then publish one immutable batch in a single operation.

    Does not run the workflow. Scheduler claims the complete batch later.
    """
    if workflow.user_id != user_id:
        raise ValueError("Workflow not found")
    if not os.path.isfile(sales_abs) or not os.path.isfile(inventory_abs):
        raise ValueError("Both sales and inventory files are required for delivery")

    inbox = ensure_workflow_inbox(user_id, workflow.workflow_id)
    batch_id = f"b_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:10]}"
    staging_root = os.path.join(inbox["batches_abs"], ".staging")
    os.makedirs(staging_root, exist_ok=True)
    staging_dir = os.path.join(staging_root, batch_id)
    os.makedirs(staging_dir, exist_ok=True)
    staged_sales = os.path.join(staging_dir, "sales.csv")
    staged_inv = os.path.join(staging_dir, "inventory.csv")
    shutil.copy2(sales_abs, staged_sales)
    shutil.copy2(inventory_abs, staged_inv)
    meta = {
        "batch_id": batch_id,
        "status": "ready",
        "source": source,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "sales_file": "sales.csv",
        "inventory_file": "inventory.csv",
    }
    _write_batch_meta(staging_dir, meta)
    # Publish complete batch directory in one replace into batches/
    final_dir = os.path.join(inbox["batches_abs"], batch_id)
    if os.path.exists(final_dir):
        shutil.rmtree(final_dir, ignore_errors=True)
    os.replace(staging_dir, final_dir)

    delivery = {
        "status": "queued",
        "batch_id": batch_id,
        "sales_file": "sales.csv",
        "inventory_file": "inventory.csv",
        "delivered_at": meta["created_at"],
        "source": source,
        "message": f"Batch {batch_id} queued for the next scheduled run (not run immediately).",
        "inbox_rel": inbox["inbox_rel"],
        "blocked_reason": None,
    }
    rules = dict(workflow.rules or {})
    rules["delivery"] = delivery
    # A new complete batch supersedes any earlier failed attempt.
    schedule = dict(rules.get("schedule") or {})
    if schedule:
        schedule["last_error"] = None
        rules["schedule"] = schedule
    rules.pop("last_blocked_attempt", None)
    workflow.rules = rules
    db.commit()
    db.refresh(workflow)
    return {"workflow_id": workflow.workflow_id, **delivery}


def deliver_fixture_to_inbox(
    db: Session,
    user_id: int,
    workflow: ShiftWorkflow,
    *,
    fixture: str = "D",
) -> Dict[str, Any]:
    sales_src, inv_src = _demo_source(fixture)
    return deliver_inbox_pair(
        db,
        user_id,
        workflow,
        sales_abs=str(sales_src),
        inventory_abs=str(inv_src),
        source=f"sample_{fixture.upper()}",
    )


def get_delivery_status(workflow: ShiftWorkflow) -> Dict[str, Any]:
    rules = workflow.rules or {}
    delivery = dict(rules.get("delivery") or {})
    schedule = rules.get("schedule") or {}
    inbox_rel = delivery.get("inbox_rel") or schedule.get("inbox_rel")
    status = delivery.get("status") or "idle"
    # A schedule-level error describes an earlier attempt. It only explains the
    # delivery state when nothing newer has been delivered; a freshly queued or
    # processing batch must not inherit the previous batch's failure.
    blocked = delivery.get("blocked_reason")
    if not blocked and status == "idle":
        blocked = schedule.get("last_error")
    if blocked and status in ("queued", "processing", "idle"):
        status = "blocked"
        delivery["blocked_reason"] = blocked
        delivery["message"] = blocked
    return {
        "workflow_id": workflow.workflow_id,
        "status": status,
        "batch_id": delivery.get("batch_id"),
        "sales_file": delivery.get("sales_file"),
        "inventory_file": delivery.get("inventory_file"),
        "delivered_at": delivery.get("delivered_at"),
        "source": delivery.get("source"),
        "message": delivery.get("message"),
        "inbox_rel": inbox_rel,
        "blocked_reason": delivery.get("blocked_reason") or blocked,
    }


def set_delivery_status(
    db: Session,
    workflow: ShiftWorkflow,
    status: str,
    message: Optional[str] = None,
    *,
    batch_id: Optional[str] = None,
) -> None:
    rules = dict(workflow.rules or {})
    delivery = dict(rules.get("delivery") or {})
    if not delivery and not batch_id:
        return
    delivery["status"] = status
    if batch_id:
        delivery["batch_id"] = batch_id
    if message is not None:
        delivery["message"] = message
    if status == "blocked":
        delivery["blocked_reason"] = message or delivery.get("blocked_reason")
    rules["delivery"] = delivery
    workflow.rules = rules
    db.commit()


def inspect_schema(user_id: int, file_path: str, *, sample_rows: int = 5) -> Dict[str, Any]:
    abs_path = resolve_user_upload(user_id, file_path)
    df, _ = _load_dataframe(abs_path)
    sample = df.head(sample_rows).where(pd.notnull(df.head(sample_rows)), None)
    return {
        "file_path": relative_to_cwd(abs_path),
        "columns": list(df.columns.astype(str)),
        "dtypes": {str(c): str(t) for c, t in df.dtypes.items()},
        "sample_rows": sample.to_dict(orient="records"),
        "row_count": int(len(df)),
    }


def _demo_source(fixture: str = "A") -> Tuple[Path, Path]:
    # Prefer static/demo/shift; fall back to tests/fixtures/shift
    for base in (DEMO_SHIFT_DIR, FIXTURE_SHIFT_DIR):
        sales = base / f"fixture_{fixture.lower()}" / "sales.csv"
        inv = base / f"fixture_{fixture.lower()}" / "inventory.csv"
        if sales.is_file() and inv.is_file():
            return sales, inv
    # Flat layout fallback
    for base in (DEMO_SHIFT_DIR, FIXTURE_SHIFT_DIR):
        sales = base / "sales.csv"
        inv = base / "inventory.csv"
        if sales.is_file() and inv.is_file():
            return sales, inv
    raise FileNotFoundError("Shift sample CSVs not found under static/demo/shift or tests/fixtures/shift")


def uses_sample_data(workflow: ShiftWorkflow) -> bool:
    """True while the workflow runs on the bundled demo datasets; false once real data replaces them
    (new paths, or a delivered batch that did not come from the bundled samples)."""
    names = [os.path.basename(workflow.sales_path or ""), os.path.basename(workflow.inventory_path or "")]
    if not any(n.startswith("shift_sample_") for n in names):
        return False
    source = str(((workflow.rules or {}).get("delivery") or {}).get("source") or "")
    return not source or source.startswith("sample_")


def load_sample_datasets(user_id: int, fixture: str = "A") -> Dict[str, str]:
    sales_src, inv_src = _demo_source(fixture)
    dest_dir = ensure_user_upload_dir(user_id)
    sales_name = f"shift_sample_{fixture.lower()}_sales.csv"
    inv_name = f"shift_sample_{fixture.lower()}_inventory.csv"
    sales_dest = os.path.join(dest_dir, sales_name)
    inv_dest = os.path.join(dest_dir, inv_name)
    shutil.copy2(sales_src, sales_dest)
    shutil.copy2(inv_src, inv_dest)
    return {
        "sales_path": relative_to_cwd(sales_dest),
        "inventory_path": relative_to_cwd(inv_dest),
        "fixture": fixture.upper(),
        "as_of_date": SAMPLE_AS_OF_DATE,
    }


def _infer_as_of_for_paths(
    user_id: int,
    inventory_path: Optional[str],
    *,
    mapping: Optional[Dict[str, Any]] = None,
    use_samples: bool = False,
    explicit_as_of: Optional[str] = None,
) -> Dict[str, Any]:
    if use_samples:
        return {
            "as_of_date": SAMPLE_AS_OF_DATE,
            "needs_confirmation": False,
            "reason": f"Bundled sample uses fixed demo as-of date {SAMPLE_AS_OF_DATE}.",
            "candidate_dates": [SAMPLE_AS_OF_DATE],
            "date_column": "inventory_as_of",
            "source": "sample",
        }
    if explicit_as_of:
        return {
            "as_of_date": explicit_as_of,
            "needs_confirmation": False,
            "reason": f"Using provided as-of date {explicit_as_of}.",
            "candidate_dates": [explicit_as_of],
            "date_column": None,
            "source": "user",
        }
    if not inventory_path:
        return {
            "as_of_date": None,
            "needs_confirmation": True,
            "reason": "Select an inventory file so Shift can infer the as-of date.",
            "candidate_dates": [],
            "date_column": None,
            "source": "missing",
        }
    abs_path = resolve_user_upload(user_id, inventory_path)
    df, _ = _load_dataframe(abs_path)
    date_col = None
    if mapping and mapping.get("inventory"):
        date_col = mapping["inventory"].get("inventory_as_of")
    inferred = infer_as_of_from_inventory(df, date_column=date_col)
    inferred["source"] = "inferred"
    return inferred


def create_workflow(
    db: Session,
    user_id: int,
    *,
    goal: str,
    sales_path: Optional[str] = None,
    inventory_path: Optional[str] = None,
    use_samples: bool = False,
    lookback_days: int = 7,
    risk_days: int = 7,
    as_of_date: Optional[str] = None,
) -> ShiftWorkflow:
    plan = interpret_goal(goal)
    if use_samples:
        loaded = load_sample_datasets(user_id, "A")
        sales_path = loaded["sales_path"]
        inventory_path = loaded["inventory_path"]
        as_of_date = SAMPLE_AS_OF_DATE
    if sales_path:
        sales_path = relative_to_cwd(resolve_user_upload(user_id, sales_path))
    if inventory_path:
        inventory_path = relative_to_cwd(resolve_user_upload(user_id, inventory_path))

    as_of_info = _infer_as_of_for_paths(
        user_id,
        inventory_path,
        use_samples=use_samples,
        explicit_as_of=as_of_date if not use_samples else SAMPLE_AS_OF_DATE,
    )
    resolved_as_of = as_of_info.get("as_of_date")

    detailed = build_stockout_plan(
        sales_path=sales_path,
        inventory_path=inventory_path,
        lookback_days=lookback_days,
        risk_days=risk_days,
    )
    if not plan.supported:
        detailed = plan
    if as_of_info.get("needs_confirmation"):
        detailed.questions.append(as_of_info.get("reason") or "Confirm the as-of date.")

    wf = ShiftWorkflow(
        workflow_id=str(uuid.uuid4()),
        user_id=user_id,
        goal=goal,
        status="draft",
        sales_path=sales_path,
        inventory_path=inventory_path,
        lookback_days=lookback_days,
        risk_days=risk_days,
        as_of_date=resolved_as_of,
        plan=detailed.model_dump(),
        mapping=None,
        rules={
            "lookback_days": lookback_days,
            "risk_days": risk_days,
            "as_of": as_of_info,
            "use_samples": bool(use_samples),
        },
    )
    db.add(wf)
    db.commit()
    db.refresh(wf)
    return wf


def propose_mappings(user_id: int, workflow: ShiftWorkflow) -> ProposeMappingsResponse:
    if not workflow.sales_path or not workflow.inventory_path:
        raise ValueError("Workflow needs sales_path and inventory_path before proposing mappings")
    sales_info = inspect_schema(user_id, workflow.sales_path)
    inv_info = inspect_schema(user_id, workflow.inventory_path)
    sales_props, inv_props, needs = propose_sales_and_inventory_mappings(
        sales_info["columns"], inv_info["columns"]
    )
    plan = build_stockout_plan(
        sales_path=workflow.sales_path,
        inventory_path=workflow.inventory_path,
        lookback_days=workflow.lookback_days,
        risk_days=workflow.risk_days,
    )
    if needs:
        plan.questions.append("Confirm or correct the highlighted column mappings before running.")

    tentative_map = {
        "sales": mapping_dict_from_proposals(sales_props),
        "inventory": mapping_dict_from_proposals(inv_props),
    }
    use_samples = bool((workflow.rules or {}).get("use_samples"))
    as_of = _infer_as_of_for_paths(
        user_id,
        workflow.inventory_path,
        mapping=tentative_map,
        use_samples=use_samples,
        explicit_as_of=workflow.as_of_date if use_samples else None,
    )
    if as_of.get("needs_confirmation"):
        plan.questions.append(as_of.get("reason") or "Confirm the as-of date.")
        needs = True

    coverage = None
    if as_of.get("as_of_date") and tentative_map["sales"].get("sale_date"):
        sales_abs = resolve_user_upload(user_id, workflow.sales_path)
        sales_df, _ = _load_dataframe(sales_abs)
        coverage = validate_sales_coverage(
            sales_df,
            date_column=tentative_map["sales"]["sale_date"],
            as_of_date=as_of["as_of_date"],
            lookback_days=workflow.lookback_days,
        )

    return ProposeMappingsResponse(
        sales=sales_props,
        inventory=inv_props,
        needs_confirmation=needs,
        plan=plan,
        as_of=as_of,
        coverage=coverage,
    )


def confirm_mappings(db: Session, user_id: int, workflow: ShiftWorkflow, body: MappingConfirm) -> ShiftWorkflow:
    sales_cols = inspect_schema(user_id, workflow.sales_path)["columns"]
    inv_cols = inspect_schema(user_id, workflow.inventory_path)["columns"]
    mapping = {"sales": dict(body.sales), "inventory": dict(body.inventory)}
    err = validate_confirmed_mapping(mapping, sales_cols, inv_cols)
    if err:
        raise ValueError(err)
    workflow.mapping = mapping
    if body.lookback_days is not None:
        workflow.lookback_days = body.lookback_days
    if body.risk_days is not None:
        workflow.risk_days = body.risk_days

    use_samples = bool((workflow.rules or {}).get("use_samples"))
    if use_samples:
        workflow.as_of_date = SAMPLE_AS_OF_DATE
        as_of_info = {
            "as_of_date": SAMPLE_AS_OF_DATE,
            "needs_confirmation": False,
            "reason": f"Bundled sample uses fixed demo as-of date {SAMPLE_AS_OF_DATE}.",
            "source": "sample",
        }
    else:
        as_of_info = _infer_as_of_for_paths(
            user_id,
            workflow.inventory_path,
            mapping=mapping,
            use_samples=False,
            explicit_as_of=body.as_of_date,
        )
        if body.as_of_date:
            workflow.as_of_date = body.as_of_date
            as_of_info["needs_confirmation"] = False
            as_of_info["source"] = "user"
        else:
            workflow.as_of_date = as_of_info.get("as_of_date")
        if not workflow.as_of_date:
            raise ValueError(
                as_of_info.get("reason")
                or "As-of date is required. Enter the inventory snapshot date before continuing."
            )

    workflow.status = "confirmed"
    workflow.plan = build_stockout_plan(
        sales_path=workflow.sales_path,
        inventory_path=workflow.inventory_path,
        lookback_days=workflow.lookback_days,
        risk_days=workflow.risk_days,
    ).model_dump()
    rules = dict(workflow.rules or {})
    rules.update(
        {
            "lookback_days": workflow.lookback_days,
            "risk_days": workflow.risk_days,
            "as_of_date": workflow.as_of_date,
            "as_of": as_of_info,
            "sales_window": lookback_bounds(workflow.as_of_date, workflow.lookback_days)
            if workflow.as_of_date
            else None,
        }
    )
    workflow.rules = rules
    db.commit()
    db.refresh(workflow)
    return workflow


def run_quality_checks(user_id: int, workflow: ShiftWorkflow) -> Dict[str, Any]:
    if not workflow.mapping:
        raise ValueError("Confirm mappings before running quality checks")
    if not workflow.as_of_date:
        raise ValueError("Confirm the as-of date before running quality checks")
    from app.services.shift.stockout_executor import _apply_mapping, _standardize_frame

    sales_abs = resolve_user_upload(user_id, workflow.sales_path)
    inv_abs = resolve_user_upload(user_id, workflow.inventory_path)
    sales_df, _ = _load_dataframe(sales_abs)
    inv_df, _ = _load_dataframe(inv_abs)
    sales_canon = _apply_mapping(sales_df, workflow.mapping["sales"])
    inv_canon = _apply_mapping(inv_df, workflow.mapping["inventory"])
    sales_std = _standardize_frame(sales_canon, ["sale_date"])
    inv_std = _standardize_frame(inv_canon, ["inventory_as_of"])
    raw = {
        "sales": _quality_report(
            sales_std, dataset="sales", key_col="product_id", qty_col="units_sold", date_col="sale_date"
        ),
        "inventory": _quality_report(
            inv_std,
            dataset="inventory",
            key_col="product_id",
            qty_col="stock_quantity",
            date_col="inventory_as_of",
        ),
        "cross": _cross_match_report(sales_std, inv_std),
    }
    coverage = validate_sales_coverage(
        sales_std,
        date_column="sale_date",
        as_of_date=workflow.as_of_date,
        lookback_days=workflow.lookback_days,
    )
    snapshot = validate_inventory_snapshot_date(
        inv_std,
        date_column="inventory_as_of",
        as_of_date=workflow.as_of_date,
    )
    summary = summarize_quality(raw)
    if coverage.get("status") in ("empty", "partial", "unknown"):
        summary["attention"].append(
            {
                "dataset": "sales",
                "issue": coverage.get("message"),
                "severity": coverage.get("rows_in_window"),
            }
        )
        if coverage.get("status") == "empty":
            summary["fixes"].append("Upload a sales export that covers the lookback window")
        summary["ok"] = False
        summary["headline"] = f"{len(summary['attention'])} item(s) need attention before you trust the brief"
    if snapshot.get("status") in ("mismatch", "unknown"):
        summary["attention"].append(
            {"dataset": "inventory", "issue": snapshot.get("message"), "severity": None}
        )
        summary["fixes"].append("Confirm the as-of date or replace the inventory snapshot")
        summary["ok"] = False
        summary["headline"] = f"{len(summary['attention'])} item(s) need attention before you trust the brief"
    return {**raw, "summary": summary, "coverage": coverage, "snapshot": snapshot}


def _previous_brief_rows(db: Session, workflow: ShiftWorkflow) -> Optional[List[Dict[str, Any]]]:
    if not workflow.last_verified_run_id:
        return None
    prev = (
        db.query(ShiftRun)
        .filter(
            ShiftRun.run_id == workflow.last_verified_run_id,
            ShiftRun.user_id == workflow.user_id,
            ShiftRun.status == "succeeded",
        )
        .first()
    )
    if not prev or not prev.brief_json:
        return None
    return (prev.brief_json or {}).get("rows")


def _assert_inputs_ready_for_run(
    user_id: int,
    *,
    sales_path: str,
    inventory_path: str,
    mapping: Dict[str, Any],
    as_of_date: str,
    lookback_days: int,
) -> Dict[str, Any]:
    """Fail closed when snapshot/coverage cannot be verified for a publishable brief."""
    sales_abs = resolve_user_upload(user_id, sales_path)
    inv_abs = resolve_user_upload(user_id, inventory_path)
    sales_df, _ = _load_dataframe(sales_abs)
    inv_df, _ = _load_dataframe(inv_abs)
    sales_map = (mapping or {}).get("sales") or {}
    inv_map = (mapping or {}).get("inventory") or {}
    sale_date_col = sales_map.get("sale_date")
    inv_date_col = inv_map.get("inventory_as_of")
    if not sale_date_col or sale_date_col not in sales_df.columns:
        raise ValueError("Sales mapping is missing a usable sale date column; coverage cannot be verified.")
    if not inv_date_col or inv_date_col not in inv_df.columns:
        raise ValueError("Inventory mapping is missing a usable snapshot date column.")

    snapshot = validate_inventory_snapshot_date(
        inv_df, date_column=inv_date_col, as_of_date=as_of_date
    )
    coverage = validate_sales_coverage(
        sales_df,
        date_column=sale_date_col,
        as_of_date=as_of_date,
        lookback_days=lookback_days,
    )
    if snapshot.get("status") != "ok":
        raise ValueError(
            snapshot.get("message")
            or f"Inventory snapshot for as-of {as_of_date} could not be verified."
        )
    if coverage.get("status") != "full":
        raise ValueError(
            coverage.get("message")
            or "Sales coverage for the lookback window could not be verified."
        )
    return {"snapshot": snapshot, "coverage": coverage}


def _active_run(db: Session, workflow: ShiftWorkflow) -> Optional[ShiftRun]:
    return (
        db.query(ShiftRun)
        .filter(
            ShiftRun.workflow_id == workflow.workflow_id,
            ShiftRun.user_id == workflow.user_id,
            ShiftRun.status.in_(("pending", "running")),
        )
        .order_by(*shift_runs.RUN_ORDER)
        .first()
    )


def active_run_for(db: Session, workflow: ShiftWorkflow) -> Optional[ShiftRun]:
    """A pending/running run of this workflow, read fresh from the database."""
    return _active_run(db, workflow)


def build_and_run_stockout(
    db: Session,
    user_id: int,
    workflow: ShiftWorkflow,
    *,
    inventory_path: Optional[str] = None,
    sales_path: Optional[str] = None,
    as_of_date: Optional[str] = None,
    lookback_days: Optional[int] = None,
    background_tasks: Optional[BackgroundTasks] = None,
    run_async: bool = True,
    triggered_by: str = "shift",
) -> Tuple[ShiftRun, Any]:
    if workflow.status not in ("confirmed", "stale") and not workflow.mapping:
        raise ValueError("Confirm mappings before running the stockout pipeline")
    if not workflow.mapping:
        raise ValueError("Workflow mapping is required")

    active = _active_run(db, workflow)
    if active:
        raise ValueError(
            f"A run is already in progress ({active.status}). Wait for it to finish before starting another."
        )

    resolved_sales = sales_path or workflow.sales_path
    inv_path = inventory_path or workflow.inventory_path
    if not resolved_sales or not inv_path:
        raise ValueError("sales_path and inventory_path are required")

    # Validate ownership early
    sales_abs = resolve_user_upload(user_id, resolved_sales)
    inv_abs = resolve_user_upload(user_id, inv_path)
    sales_rel = relative_to_cwd(sales_abs)
    inv_rel = relative_to_cwd(inv_abs)
    # Keep prior verified paths on the workflow until a run succeeds; runs store the attempt paths.
    if not inventory_path and not sales_path:
        workflow.sales_path = sales_rel
        workflow.inventory_path = inv_rel

    if lookback_days is not None:
        workflow.lookback_days = lookback_days

    use_samples = bool((workflow.rules or {}).get("use_samples"))
    run_as_of: Optional[str] = None
    as_of_info: Dict[str, Any] = {}
    if use_samples and not inventory_path and not sales_path:
        run_as_of = SAMPLE_AS_OF_DATE
        as_of_info = {
            "as_of_date": SAMPLE_AS_OF_DATE,
            "needs_confirmation": False,
            "reason": f"Bundled sample uses fixed demo as-of date {SAMPLE_AS_OF_DATE}.",
            "source": "sample",
        }
        workflow.as_of_date = SAMPLE_AS_OF_DATE
    else:
        as_of_info = _infer_as_of_for_paths(
            user_id,
            inv_rel,
            mapping=workflow.mapping,
            use_samples=False,
            explicit_as_of=as_of_date or (None if inventory_path else workflow.as_of_date),
        )
        if as_of_date:
            run_as_of = as_of_date
        elif inventory_path:
            run_as_of = as_of_info.get("as_of_date")
        else:
            run_as_of = as_of_date or workflow.as_of_date or as_of_info.get("as_of_date")
        if not run_as_of:
            raise ValueError(
                as_of_info.get("reason")
                or "As-of date is required. Enter the inventory snapshot date before running."
            )
        # Do not overwrite the verified workflow as-of until this attempt succeeds.
        if not inventory_path and not sales_path and not workflow.as_of_date:
            workflow.as_of_date = run_as_of

    readiness = _assert_inputs_ready_for_run(
        user_id,
        sales_path=sales_rel,
        inventory_path=inv_rel,
        mapping=workflow.mapping or {},
        as_of_date=run_as_of or "",
        lookback_days=workflow.lookback_days,
    )
    rules = dict(workflow.rules or {})
    rules["as_of"] = as_of_info
    rules["sales_window"] = lookback_bounds(run_as_of or workflow.as_of_date or "", workflow.lookback_days)
    rules["last_attempt"] = {
        "as_of_date": run_as_of,
        "sales_path": sales_rel,
        "inventory_path": inv_rel,
        "coverage": readiness.get("coverage"),
        "snapshot": readiness.get("snapshot"),
    }
    workflow.rules = rules

    db.commit()
    db.refresh(workflow)

    run = ShiftRun(
        run_id=str(uuid.uuid4()),
        workflow_id=workflow.workflow_id,
        user_id=user_id,
        inventory_path=inv_rel,
        sales_path=sales_rel,
        status="pending",
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    previous_rows = _previous_brief_rows(db, workflow)
    params = {
        "sales_path": sales_rel,
        "inventory_path": inv_rel,
        "mapping": workflow.mapping,
        "lookback_days": workflow.lookback_days,
        "risk_days": workflow.risk_days,
        "as_of_date": run_as_of,
        "workflow_id": workflow.workflow_id,
        "run_id": run.run_id,
        "previous_brief_rows": previous_rows,
    }
    validate_job_parameters("shift_stockout", params)
    job_service = JobService(db)
    job = job_service.create_job(
        user_id=user_id,
        job_type="shift_stockout",
        parameters=params,
        triggered_by=triggered_by,
    )
    run.job_id = job.job_id
    db.commit()
    db.refresh(run)

    if run_async:
        schedule_job(job.job_id, background_tasks=background_tasks)
        db.refresh(job)
        return run, job

    run_job_by_id(job.job_id)
    # The job ran in its own session. Under snapshot isolation (MySQL REPEATABLE READ) this session would keep
    # seeing the job as pending until its transaction ends, so end it before reading the outcome.
    db.commit()
    db.expire_all()
    job = job_service.get_job_for_user(job.job_id, user_id)
    run = get_run_for_user(db, run.run_id, user_id) or run
    workflow = get_workflow_for_user(db, workflow.workflow_id, user_id) or workflow
    if run and workflow:
        sync_run_from_job(db, run, workflow)
        run = get_run_for_user(db, run.run_id, user_id) or run
        workflow = get_workflow_for_user(db, workflow.workflow_id, user_id) or workflow
    return run, job


def sync_run_from_job(db: Session, run: ShiftRun, workflow: ShiftWorkflow) -> ShiftRun:
    """Pull job result into ShiftRun after execution (also called from job runner)."""
    if not run.job_id:
        return run
    job = JobService(db).get_job_for_user(run.job_id, run.user_id)
    if not job:
        return run
    if job.status == "running":
        run.status = "running"
        db.commit()
        return run
    if job.status == "pending":
        return run
    if job.status == "succeeded" and job.result_summary:
        already = run.status == "succeeded" and bool(run.brief_json)
        summary = job.result_summary
        run.status = "succeeded"
        run.brief_json = summary.get("brief")
        run.diff_json = summary.get("diff")
        run.quality_summary = summary.get("quality_summary")
        # Merge job evidence with any Shift-added timeline/tool metadata so
        # later syncs (get_brief) do not wipe activation/scheduler progress.
        job_evidence = dict(summary.get("evidence") or {})
        existing = dict(run.evidence or {})
        preserve_keys = (
            "timeline",
            "tool_calls",
            "schedule_slot_id",
            "triggered_by",
            "batch_id",
            "previous_verified_run_id",
            "downstream",  # what happened after publication (watch evaluation); a re-sync must not erase it
        )
        for key in preserve_keys:
            if key in existing and key not in job_evidence:
                job_evidence[key] = existing[key]
            elif key in existing and existing.get(key):
                job_evidence[key] = existing[key]
        if job.triggered_by and "triggered_by" not in job_evidence:
            job_evidence["triggered_by"] = job.triggered_by
        run.evidence = job_evidence
        run.error_message = None
        if not run.verified_at:
            run.verified_at = _utcnow()
        if not run.completed_at:
            run.completed_at = _utcnow()
        # Do not flip a later failure (stale) back to confirmed when re-reading an old brief.
        if not already and not shift_runs.may_advance_verified(db, workflow, run):
            # A newer verified brief already holds the pointer: this older run keeps its own result
            # (readable by deep link) but never rolls the workflow back.
            pass
        elif not already:
            # Persist the exact predecessor before advancing last_verified_run_id so
            # watch evaluation and Ask Shift comparisons do not depend on created_at order.
            previous_verified = workflow.last_verified_run_id
            if previous_verified and previous_verified != run.run_id:
                job_evidence["previous_verified_run_id"] = previous_verified
            elif "previous_verified_run_id" not in job_evidence:
                job_evidence["previous_verified_run_id"] = previous_verified
            run.evidence = job_evidence
            workflow.last_verified_run_id = run.run_id
            workflow.status = "confirmed"
            if summary.get("as_of_date"):
                workflow.as_of_date = summary["as_of_date"]
            if summary.get("sales_path"):
                workflow.sales_path = summary["sales_path"]
            if summary.get("inventory_path"):
                workflow.inventory_path = summary["inventory_path"]
            rules = dict(workflow.rules or {})
            rules.pop("last_failed_attempt", None)
            workflow.rules = rules
        db.commit()
        db.refresh(run)
        if not already:
            # This sync is what made the run verified (the job-completion hook did not): do the downstream work.
            from app.services.shift import publication

            publication.finalize_verified(db, workflow, run)
        return run
    if job.status == "failed":
        if run.status != "failed":
            run.status = "failed"
            run.error_message = job.error_message
            run.completed_at = _utcnow()
            workflow.status = "stale"
            attempt_as_of = None
            if isinstance(job.parameters, dict):
                attempt_as_of = job.parameters.get("as_of_date")
            rules = dict(workflow.rules or {})
            rules["last_failed_attempt"] = {
                "run_id": run.run_id,
                "job_id": run.job_id,
                "as_of_date": attempt_as_of or (rules.get("last_attempt") or {}).get("as_of_date"),
                "sales_path": run.sales_path,
                "inventory_path": run.inventory_path,
                "error_message": job.error_message,
            }
            workflow.rules = rules
            if not run.evidence:
                run.evidence = {
                    "attempted_as_of_date": (rules.get("last_failed_attempt") or {}).get("as_of_date"),
                    "sales_path": run.sales_path,
                    "inventory_path": run.inventory_path,
                }
            db.commit()
            db.refresh(run)
        return run
    return run


def get_brief(db: Session, user_id: int, workflow: ShiftWorkflow, run_id: Optional[str] = None) -> Dict[str, Any]:
    run: Optional[ShiftRun] = None
    if run_id:
        run = get_run_for_user(db, run_id, user_id)
    else:
        # No run named: the authoritative latest verified brief (never "the newest run").
        run = shift_runs.latest_verified(db, workflow)

    explicit_run = bool(run_id)
    stale = workflow.status == "stale"
    if run and run.job_id:
        sync_run_from_job(db, run, workflow)
        db.refresh(run)
        db.refresh(workflow)
        stale = workflow.status == "stale"
    # Opening a specific succeeded historical run should keep that brief visible
    # without the workflow-level stale banner hiding yesterday's evidence.
    if explicit_run and run and run.status == "succeeded":
        stale = False

    if not run:
        return {
            "workflow_id": workflow.workflow_id,
            "run_id": "",
            "status": "empty",
            "stale": stale,
            "as_of_date": workflow.as_of_date,
            "lookback_days": workflow.lookback_days,
            "risk_days": workflow.risk_days,
            "rows": [],
            "error_message": "No verified brief yet",
        }

    brief = run.brief_json or {}
    rows = brief.get("rows") if isinstance(brief, dict) else None
    if rows is None and isinstance(brief, dict) and "product_id" not in brief:
        rows = []
    elif rows is None:
        rows = brief.get("rows", []) if isinstance(brief, dict) else []

    # If latest run failed, still surface last verified brief when available
    display_run = run
    if run.status == "failed" and workflow.last_verified_run_id and workflow.last_verified_run_id != run.run_id:
        verified = get_run_for_user(db, workflow.last_verified_run_id, user_id)
        if verified and verified.status == "succeeded":
            display_run = verified
            brief = verified.brief_json or {}
            rows = (brief or {}).get("rows", [])
            stale = True

    as_of = (brief or {}).get("as_of_date") or workflow.as_of_date
    verified_as_of = (brief or {}).get("as_of_date") if display_run.status == "succeeded" else None
    if not verified_as_of and workflow.last_verified_run_id:
        verified = get_run_for_user(db, workflow.last_verified_run_id, user_id)
        if verified and verified.brief_json:
            verified_as_of = (verified.brief_json or {}).get("as_of_date")
    failed_attempt = (workflow.rules or {}).get("last_failed_attempt") or {}
    latest = latest_run_for_workflow(db, workflow)
    attempted_as_of = None
    if stale or (latest and latest.status == "failed") or run.status == "failed":
        attempted_as_of = (
            failed_attempt.get("as_of_date")
            or ((latest.evidence or {}).get("attempted_as_of_date") if latest else None)
            or ((run.evidence or {}).get("attempted_as_of_date") if run.status == "failed" else None)
            or ((workflow.rules or {}).get("last_attempt") or {}).get("as_of_date")
        )
    bounds = lookback_bounds(as_of, workflow.lookback_days) if as_of else {}
    recovery = None
    if stale or run.status == "failed":
        recovery = (
            run.error_message
            or "Replace the inventory/sales file or fix the missing column, confirm the as-of date, then use Refresh with new data."
        )

    prev_verified_id = ((display_run.evidence or {}) if isinstance(display_run.evidence, dict) else {}).get(
        "previous_verified_run_id"
    )
    is_first_brief = bool(display_run.status == "succeeded" and not prev_verified_id)
    authoritative = shift_runs.latest_verified(db, workflow)
    return {
        "workflow_id": workflow.workflow_id,
        # Which run this payload describes, which is the latest verified brief, and which is the latest
        # execution attempt are three separate facts; clients must not infer one from another.
        "selected_run_id": display_run.run_id,
        "latest_verified_run_id": authoritative.run_id if authoritative else None,
        "latest_run_id": latest.run_id if latest else None,
        "latest_run_status": latest.status if latest else None,
        "is_latest_verified": bool(authoritative and display_run.run_id == authoritative.run_id),
        "run_id": display_run.run_id,
        "job_id": display_run.job_id,
        "is_first_brief": is_first_brief,
        "previous_run_id": prev_verified_id or None,
        "status": run.status,
        "stale": stale,
        "as_of_date": as_of,
        "verified_as_of_date": verified_as_of or as_of,
        "attempted_as_of_date": attempted_as_of,
        "lookback_days": workflow.lookback_days,
        "risk_days": workflow.risk_days,
        "lookback_start": (brief or {}).get("lookback_start") or bounds.get("start"),
        "lookback_end": (brief or {}).get("lookback_end") or bounds.get("end"),
        "rows": rows or [],
        "quality_summary": display_run.quality_summary or run.quality_summary,
        "diff": run.diff_json if run.status != "failed" else (run.diff_json or None),
        "error_message": run.error_message if run.status == "failed" else None,
        "recovery_action": recovery,
        "evidence": display_run.evidence or run.evidence,
        "timeline": ((display_run.evidence or {}) or {}).get("timeline")
        or ((workflow.rules or {}).get("last_schedule_timeline"))
        or ((workflow.rules or {}).get("agent") or {}).get("timeline"),
        "tool_calls": ((display_run.evidence or {}) or {}).get("tool_calls")
        or ((workflow.rules or {}).get("agent") or {}).get("tool_calls"),
    }


def get_evidence(db: Session, user_id: int, workflow: ShiftWorkflow, run_id: Optional[str] = None) -> Dict[str, Any]:
    brief = get_brief(db, user_id, workflow, run_id=run_id)
    evidence = dict(brief.get("evidence") or {})
    sales_path = evidence.get("sales_path") or workflow.sales_path
    inventory_path = evidence.get("inventory_path") or workflow.inventory_path
    job_id = brief.get("job_id")
    lineage_run_id = evidence.get("lineage_run_id")
    sales_name = os.path.basename(sales_path) if sales_path else ""
    inv_name = os.path.basename(inventory_path) if inventory_path else ""
    # Prefer the selected run's lookback over workflow.rules (which may lag after refresh).
    sales_window = {
        "start": brief.get("lookback_start")
        or ((workflow.rules or {}).get("sales_window") or {}).get("start"),
        "end": brief.get("lookback_end")
        or ((workflow.rules or {}).get("sales_window") or {}).get("end"),
    }
    if sales_path:
        resolve_user_upload(user_id, sales_path, must_exist=False)
    if inventory_path:
        resolve_user_upload(user_id, inventory_path, must_exist=False)

    lineage_url = "/tools/lineage"
    params = []
    if lineage_run_id:
        params.append(f"run_id={lineage_run_id}")
    if sales_name:
        params.append(f"file_name={sales_name}")
    if inv_name:
        params.append(f"file_name_b={inv_name}")
    if params:
        lineage_url = "/tools/lineage?" + "&".join(params)

    brief_csv = evidence.get("brief_csv")
    explore_url = evidence.get("explore_url") or "/tools/eda"
    if brief_csv:
        explore_url = f"/tools/eda?file_path={brief_csv}"

    # Saved files can vanish (container replaced without persistent storage). Rebuild them from the
    # verified brief stored in the database, or say plainly that they are gone.
    shown_run = get_run_for_user(db, brief.get("run_id"), user_id) if brief.get("run_id") else None
    artifacts = artifact_status(db, shown_run) if brief_csv else {"status": "unavailable", "recovered": [], "message": ""}

    return {
        "workflow_id": workflow.workflow_id,
        "run_id": brief.get("run_id"),
        "artifact_status": artifacts["status"],
        "artifact_message": artifacts.get("message") or None,
        "job_id": job_id,
        "sales_path": sales_path,
        "inventory_path": inventory_path,
        "mapping": workflow.mapping,
        "sales_window": sales_window,
        "quality_artifact": evidence.get("quality_artifact"),
        "brief_artifact": evidence.get("brief_artifact"),
        "brief_csv": brief_csv,
        "lineage_run_id": lineage_run_id,
        "explore_url": explore_url,
        "lineage_url": lineage_url,
        "lineage_sales_url": f"/tools/lineage?file_name={sales_name}" if sales_name else "/tools/lineage",
        "lineage_inventory_url": f"/tools/lineage?file_name={inv_name}" if inv_name else "/tools/lineage",
        "jobs_url": f"/tools/jobs?job_id={job_id}" if job_id else "/tools/jobs",
        "display": _evidence_display(brief, workflow, shown_run, sales_name, inv_name, sales_window),
    }


def _evidence_display(brief, workflow, run, sales_name, inv_name, sales_window) -> Dict[str, Any]:
    """The plain-language evidence summary: no internal paths, no ids."""
    verified = bool(run is not None and run.status == "succeeded")
    lookback = brief.get("lookback_days") or workflow.lookback_days or 7
    risk = brief.get("risk_days") or workflow.risk_days or 7
    verified_at = getattr(run, "verified_at", None) if run is not None else None
    if verified_at is not None and getattr(verified_at, "tzinfo", None) is None:
        verified_at = verified_at.replace(tzinfo=timezone.utc)
    return {
        "sales_file": sales_name or None,
        "inventory_file": inv_name or None,
        "sales_window": sales_window,
        "inventory_snapshot_date": brief.get("as_of_date"),
        "formula": (
            f"Days of cover = stock on hand ÷ average daily sales over the last {lookback} days. "
            f"A product is at risk when cover is below {risk} days."
        ),
        "quality_status": "Passed" if verified else "Not verified",
        "mapping_approval": "Approved" if workflow.mapping else "Not recorded",
        "verified_at": verified_at.isoformat() if verified_at else None,
        "data_source": "Sample data" if uses_sample_data(workflow) else "Your data",
    }


def latest_run_for_workflow(db: Session, workflow: ShiftWorkflow) -> Optional[ShiftRun]:
    """The latest execution attempt (any status). Not the same thing as the latest verified brief."""
    return shift_runs.latest_attempt(db, workflow)


def ui_step_for_workflow(workflow: ShiftWorkflow, latest: Optional[ShiftRun] = None) -> str:
    if latest and latest.status in ("pending", "running", "succeeded", "failed"):
        return "brief"
    if workflow.mapping and workflow.status in ("confirmed", "stale"):
        return "quality" if not workflow.last_verified_run_id else "brief"
    if workflow.sales_path and workflow.inventory_path:
        return "map"
    return "goal"


def enrich_workflow_dict(db: Session, workflow: ShiftWorkflow) -> Dict[str, Any]:
    latest = latest_run_for_workflow(db, workflow)
    as_of_meta = (workflow.rules or {}).get("as_of") or {}
    return {
        "last_run_status": latest.status if latest else None,
        "last_run_id": latest.run_id if latest else None,
        "last_job_id": latest.job_id if latest else None,
        "as_of_needs_confirmation": bool(as_of_meta.get("needs_confirmation")),
        "open_url": f"/tools/shift?workflow_id={workflow.workflow_id}",
        "ui_step": ui_step_for_workflow(workflow, latest),
        "latest_run": latest,
    }


def resume_workflow(db: Session, user_id: int, workflow: ShiftWorkflow) -> Dict[str, Any]:
    latest = latest_run_for_workflow(db, workflow)
    if latest and latest.job_id:
        sync_run_from_job(db, latest, workflow)
        db.refresh(latest)
        db.refresh(workflow)
    brief = None
    evidence = None
    verified = shift_runs.latest_verified(db, workflow)
    if verified is not None:
        # The workspace opens on the authoritative latest verified brief. The latest *attempt* only
        # decides the status banner: a failed attempt marks it stale; a pending/running one never
        # replaces it, and neither does the creation order of runs.
        failed_attempt = latest if (latest and latest.status == "failed") else None
        brief = get_brief(db, user_id, workflow, run_id=(failed_attempt.run_id if failed_attempt else None))
        if brief.get("run_id") != verified.run_id:  # defensive: always land on the verified run
            brief = get_brief(db, user_id, workflow, run_id=verified.run_id)
        evidence = get_evidence(db, user_id, workflow, run_id=verified.run_id)
    elif latest and latest.status in ("succeeded", "failed"):
        brief = get_brief(db, user_id, workflow, run_id=latest.run_id)
        evidence = get_evidence(db, user_id, workflow, run_id=brief.get("run_id"))
    proposals = None
    quality = None
    if workflow.sales_path and workflow.inventory_path and not (
        latest and latest.status in ("succeeded", "failed", "pending", "running")
    ):
        try:
            proposals = propose_mappings(user_id, workflow).model_dump()
        except Exception:
            proposals = None
    if workflow.mapping and workflow.as_of_date and not (latest and latest.status == "succeeded"):
        try:
            quality = run_quality_checks(user_id, workflow)
        except Exception:
            quality = None
    return {
        "workflow": workflow,
        "latest_run": latest,
        "brief": brief,
        "evidence": evidence,
        "proposals": proposals,
        "quality": quality,
        "enrichment": enrich_workflow_dict(db, workflow),
    }


def auto_confirm_from_proposals(db: Session, user_id: int, workflow: ShiftWorkflow) -> ShiftWorkflow:
    """Helper for tests/demo when proposals are high-confidence."""
    proposal = propose_mappings(user_id, workflow)
    body = MappingConfirm(
        sales=mapping_dict_from_proposals(proposal.sales),
        inventory=mapping_dict_from_proposals(proposal.inventory),
        lookback_days=workflow.lookback_days,
        risk_days=workflow.risk_days,
        as_of_date=workflow.as_of_date or SAMPLE_AS_OF_DATE,
    )
    return confirm_mappings(db, user_id, workflow, body)
