"""Create a fresh sample-data workflow with three verified briefs created back to back (local QA helper).

    FAIR_USE_MAX_JOBS_PER_DAY=500 .venv/bin/python scripts/shift_make_demo_workflow.py [username]

Rules only: the model is disabled for this process, so it makes no paid request. Local database only.
"""
import os, sys, time
from datetime import datetime, timedelta, timezone

os.environ["SHIFT_LLM_NO_LOCAL_ENV"] = "1"
os.environ["SHIFT_LLM_DISABLED"] = "1"
os.environ["SHIFT_SCHEDULER_DISABLED"] = "1"
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)
os.chdir(REPO_ROOT)

from fastapi.testclient import TestClient
from app.database import SessionLocal
from app.main import app
from app.models.shift import ShiftRun
from app.services.auth import create_access_token
from app.services.shift import tools as shift_tools
from app.services.shift.scheduler import claim_due_workflows, execute_scheduled_workflow
from app.models.user import User

USERNAME = sys.argv[1] if len(sys.argv) > 1 else "shift_demo"
db = SessionLocal()
user = db.query(User).filter(User.username == USERNAME).first()
uid = user.id
db.close()
cookies = {"session_token": create_access_token(data={"sub": USERNAME})}
c = TestClient(app)
samples = c.post("/api/shift/samples?fixture=A", cookies=cookies).json()
goal = "Every morning at 9, use my sales and inventory data to tell me which products could run out in the next seven days."
act = c.post("/api/shift/agent/activate", json={"instruction": goal, "sales_path": samples["sales_path"], "inventory_path": samples["inventory_path"], "schedule_type": "cron_daily", "hour": 9, "minute": 0, "run_now": True, "run_async": False}, cookies=cookies).json()
wid = act["workflow_id"]


def deliver(fixture):
    c.post(f"/api/shift/workflows/{wid}/deliver-sample?fixture={fixture}", cookies=cookies)
    d = SessionLocal()
    try:
        wf = shift_tools.get_workflow_for_user(d, wid, uid)
        rules = dict(wf.rules)
        sch = dict(rules["schedule"])
        sch["next_run_at"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
        for k in ("claim_status", "claimed_slot_id", "claimed_batch_id", "last_slot_id"):
            sch[k] = None
        rules["schedule"] = sch
        wf.rules = rules
        d.commit()
        claim_due_workflows(d)
        wf = shift_tools.get_workflow_for_user(d, wid, uid)
        return execute_scheduled_workflow(d, wf, wf.rules["schedule"])["status"]
    finally:
        d.close()


print("statuses", deliver("D"), deliver("E"))
d = SessionLocal()
wf = shift_tools.get_workflow_for_user(d, wid, uid)
runs = d.query(ShiftRun).filter(ShiftRun.workflow_id == wid).order_by(ShiftRun.id).all()
for r in runs:
    print(r.id, r.run_id[:8], r.status, r.created_at, (r.brief_json or {}).get("as_of_date"))
print("last_verified", wf.last_verified_run_id[:8], "workflow", wid)
d.close()
