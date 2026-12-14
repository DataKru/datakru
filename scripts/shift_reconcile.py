"""Repair Shift workflows hurt by the stale-snapshot publication defect. DRY-RUN BY DEFAULT.

    python scripts/shift_reconcile.py <workflow_id> [<workflow_id> ...]            # print the plan, change nothing
    python scripts/shift_reconcile.py --all-inconsistent                           # scan every workflow, change nothing
    python scripts/shift_reconcile.py <workflow_id> --apply                        # perform exactly the planned actions

It never edits a brief, a verified-brief pointer, usage records or a genuine failure, and each action is
idempotent. Run it against production only after explicit approval, with a database backup taken first.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("workflow_ids", nargs="*")
    ap.add_argument("--all-inconsistent", action="store_true")
    ap.add_argument("--apply", action="store_true", help="perform the planned actions (default: dry-run)")
    args = ap.parse_args()
    if not args.workflow_ids and not args.all_inconsistent:
        ap.error("give workflow ids or --all-inconsistent")

    with contextlib.redirect_stdout(io.StringIO()):  # imports print the database driver line
        from app.database import SessionLocal
        from app.models.shift import ShiftWorkflow
        from app.services.shift import reconcile

    db = SessionLocal()
    try:
        q = db.query(ShiftWorkflow)
        if args.workflow_ids:
            q = q.filter(ShiftWorkflow.workflow_id.in_(args.workflow_ids))
        rows = q.all()
        print(f"mode: {'APPLY' if args.apply else 'DRY-RUN (no changes)'}  workflows scanned: {len(rows)}")
        dirty = 0
        for wf in rows:
            plan = reconcile.plan_workflow(db, wf)
            if plan["consistent"]:
                if args.workflow_ids:
                    print(json.dumps({"workflow_id": wf.workflow_id, "consistent": True}))
                continue
            dirty += 1
            print(json.dumps(plan, indent=2, default=str))
            if args.apply:
                print("applied:", json.dumps(reconcile.apply_plan(db, wf, plan), indent=2, default=str))
        print(f"workflows needing repair: {dirty}")
        db.rollback()  # the planning pass is read-only; nothing is left open
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
