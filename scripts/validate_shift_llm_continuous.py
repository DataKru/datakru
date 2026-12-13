#!/usr/bin/env python3
"""Whole-sequence validation against a REAL running server, with a local synthetic model provider.

natural-language instruction -> model interpretation -> inspect/map/quality/stockout -> verified brief ->
follow-up question -> watch proposal -> user approval -> new data delivery -> scheduled processing (with no
client connected) -> updated brief -> watch notification -> evidence and lineage.

The "model" is a local OpenAI-compatible stand-in (see tests/fake_llm.py), so this proves the wiring, the
scheduler running unattended, and that the scheduler never calls a model. It does NOT prove behaviour of a
real provider. Uses synthetic fixtures only. Server: http://127.0.0.1:8012, scheduler poll 2 s.

    .venv/bin/python scripts/validate_shift_llm_continuous.py
"""

from __future__ import annotations

import os
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests"))
sys.path.insert(0, str(REPO / "scripts"))

from fake_llm import FakeProvider  # noqa: E402
from shift_live_llm_eval import mock_model  # noqa: E402

PORT = 8012
BASE = f"http://127.0.0.1:{PORT}"
PY = str(REPO / ".venv" / "bin" / "python")
FIX = REPO / "tests" / "fixtures" / "shift"
INSTRUCTION = "Every morning at 8:30, check my sales and inventory and tell me which products could run out in the next seven days."
RESULTS: list[tuple[str, bool]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append((name, bool(ok)))
    print(("PASS  " if ok else "FAIL  ") + name + (f"  :: {str(detail)[:200]}" if detail else ""), flush=True)
    return bool(ok)


def wait_for(fn, timeout=90.0, step=0.5):
    end = time.time() + timeout
    while time.time() < end:
        try:
            value = fn()
            if value:
                return value
        except Exception:
            pass
        time.sleep(step)
    return None


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="shift_llm_cont_"))
    db_path = work / "app.sqlite"
    provider = FakeProvider(mock_model).start()
    env = dict(os.environ)
    env.update(provider.env(SHIFT_LLM_DISABLED="0", SHIFT_LLM_MODEL="mock-model"))
    env.update(
        {
            "DATABASE_URL": f"sqlite:///{db_path}",
            "LINEAGE_STORAGE_PATH": str(work / "lineage"),
            "SHIFT_SCHEDULER_POLL_SECONDS": "2",
            "PYTHONPATH": str(REPO),
        }
    )
    env["SHIFT_LLM_NO_LOCAL_ENV"] = "1"  # the synthetic provider run must never pick up real credentials
    env.pop("SHIFT_SCHEDULER_DISABLED", None)
    env.pop("REDIS_URL", None)
    env.pop("OPENAI_API_KEY", None)

    # user (created before the server starts)
    boot = subprocess.run(
        [
            PY,
            "-c",
            "from app.database import Base, SessionLocal, engine\nimport app.main\nfrom app.models.user import User\n"
            "from app.services.auth import create_access_token, get_password_hash\nBase.metadata.create_all(bind=engine)\n"
            "db=SessionLocal(); u=User(username='cont_val',email='cont_val@example.com',hashed_password=get_password_hash('pw'),"
            "full_name='C',is_active=True,is_admin=False); db.add(u); db.commit()\n"
            "print('TOKEN='+create_access_token(data={'sub':'cont_val'}))",
        ],
        cwd=REPO,
        env={**env, "SHIFT_SCHEDULER_DISABLED": "1"},
        capture_output=True,
        text=True,
        timeout=120,
    )
    token = next((l.split("=", 1)[1] for l in boot.stdout.splitlines() if l.startswith("TOKEN=")), None)
    if not token:
        print(boot.stderr[-1500:])
        return 2

    log = open(work / "server.log", "w")
    proc = subprocess.Popen(
        [PY, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=REPO,
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    created_uploads: list[Path] = []
    try:
        if not wait_for(lambda: requests.get(f"{BASE}/health", timeout=2).status_code == 200):
            print("server did not start; log:", work / "server.log")
            return 2

        def api():
            s = requests.Session()
            s.cookies.set("session_token", token)
            return s

        s = api()
        post = lambda path, body=None, **kw: s.post(BASE + path, json=body, timeout=120, **kw)
        get = lambda path: s.get(BASE + path, timeout=60)

        def upload(name, path):
            r = s.post(BASE + "/api/ingestion/upload-file", files={"file": (name, path.read_bytes(), "text/csv")}, timeout=60)
            r.raise_for_status()
            data = r.json()
            return data.get("file_path") or data.get("path")

        sales = upload("sales.csv", FIX / "fixture_a" / "sales.csv")
        inv = upload("inventory.csv", FIX / "fixture_a" / "inventory.csv")
        created_uploads += [REPO / sales, REPO / inv]

        # 1-2. instruction -> model interpretation
        interp = post("/api/shift/agent/interpret", {"instruction": INSTRUCTION, "sales_path": sales, "inventory_path": inv}).json()
        m = interp.get("interpreter_meta", {})
        sch = interp.get("schedule", {})
        check("1. instruction interpreted by the (synthetic) model", interp.get("interpreter") == "model" and m.get("used_model"), str(m))
        check("   schedule read as 08:30, 7-day window", (sch.get("hour"), sch.get("minute"), sch.get("risk_days")) == (8, 30, 7), str(sch))
        check("   no key / endpoint in the response", "synthetic-test-key" not in str(interp) and "127.0.0.1" not in str(interp))

        # 3-6. inspect -> mapping -> quality -> stockout -> verified brief (activation runs the pipeline)
        act = post(
            "/api/shift/agent/activate",
            {"instruction": INSTRUCTION, "sales_path": sales, "inventory_path": inv, "schedule_type": "interval", "interval_seconds": 12, "run_now": True, "run_async": False},
        )
        check("2. workflow activated", act.status_code == 200, act.text[:200])
        body = act.json()
        wid = body["workflow_id"]
        steps = [t.get("status") for t in (body.get("brief") or {}).get("timeline", [])]
        check("   inspect/map/quality/calculate/verify/publish all completed", bool(steps) and all(x == "completed" for x in steps), str(steps))
        brief1 = get(f"/api/shift/workflows/{wid}/brief").json()
        check("3. verified brief for 2026-03-07", brief1.get("as_of_date") == "2026-03-07" and bool(brief1.get("rows")), str(brief1.get("as_of_date")))
        at_risk = sorted(r["product_id"] for r in brief1["rows"] if r.get("at_risk"))
        check("   at-risk products match the fixture (P1, P3)", at_risk == ["P1", "P3"], str(at_risk))

        # 7. follow-up question via the model router
        before_asks = len(provider.requests)
        q = post(f"/api/shift/workflows/{wid}/ask", {"question": "Why did P2 suddenly become a risk?"}).json()
        check("4. follow-up question routed by the model, answered from the brief", q["interpreter"] == "model" and q["status"] == "baseline", f"{q['interpreter']} {q['status']}")
        check("   exactly one provider request for the question", len(provider.requests) - before_asks == 1)

        # 8-9. watch proposal -> explicit user approval
        prop = post(f"/api/shift/workflows/{wid}/ask", {"question": "Tell me when P2 gets back to seven days of cover."}).json()
        pid = (prop.get("proposal") or {}).get("proposal_id")
        check("5. watch proposed; nothing saved yet", prop["status"] == "needs_approval" and get(f"/api/shift/workflows/{wid}/watches").json()["watches"] == [])
        n_req = len(provider.requests)
        appr = post(f"/api/shift/workflows/{wid}/ask", {"question": "approve", "approve_watch": True, "proposal_id": pid, "watch_product_id": "P2", "watch_threshold_days": 7}).json()
        check("6. user approval saved exactly one watch, with no model call", appr["status"] == "ok" and len(get(f"/api/shift/workflows/{wid}/watches").json()["watches"]) == 1 and len(provider.requests) == n_req)

        # 10-12. the browser is "closed": no HTTP request is made while data is delivered and processed
        def runs_in_db():
            con = sqlite3.connect(db_path)
            try:
                return con.execute("select count(*) from shift_runs where workflow_id=? and status in ('succeeded','completed','verified')", (wid,)).fetchone()[0]
            finally:
                con.close()

        def runs_any():
            con = sqlite3.connect(db_path)
            try:
                return con.execute("select count(*) from shift_runs where workflow_id=?", (wid,)).fetchone()[0]
            finally:
                con.close()

        for fixture, expected_runs, label, as_of in (("D", 2, "8 March", "2026-03-08"), ("E", 3, "9 March", "2026-03-09")):
            d = post(f"/api/shift/workflows/{wid}/deliver-sample?fixture={fixture}")
            check(f"7. {label} data delivered (queued for the scheduler)", d.status_code == 200 and d.json().get("status") == "queued", d.text[:120])
            llm_before = len(provider.requests)
            s.close()  # the browser tab is closed from here: no requests until the DB shows the run
            ok = wait_for(lambda: runs_any() >= expected_runs, timeout=90, step=1.0)
            check(f"8. scheduler processed the {label} delivery with no client connected", bool(ok), f"runs={runs_any()}")
            s = api()
            # The run row appears when processing starts; wait for the verified brief it publishes.
            published = wait_for(lambda: get(f"/api/shift/workflows/{wid}/brief").json().get("as_of_date") == as_of, timeout=60, step=1.0)
            check(f"   the {label} brief was published ({as_of})", bool(published))
            check("   the scheduler made no model calls", len(provider.requests) == llm_before, f"{len(provider.requests) - llm_before} calls")

        # 13-15. updated brief, watch notification, evidence + lineage
        brief3 = get(f"/api/shift/workflows/{wid}/brief").json()
        check("9. updated brief is for 2026-03-09", brief3.get("as_of_date") == "2026-03-09", str(brief3.get("as_of_date")))
        w = get(f"/api/shift/workflows/{wid}/watches").json()
        triggered = [x for x in w["watches"] if x.get("status") == "triggered"]
        check("10. P2 watch triggered once (8.75 days >= 7)", len(triggered) == 1 and triggered[0]["product_id"] == "P2", str(w["watches"]))
        check("    one notification, naming the run", len(w["notifications"]) == 1 and "P2" in str(w["notifications"][0]), str(w["notifications"]))
        ch = post(f"/api/shift/workflows/{wid}/ask", {"question": "Tell me what changed since the previous verified brief."}).json()
        check("11. 'what changed' answered from stored briefs", ch["tool_calls"][0]["tool"] == "summarize_changes_since_previous_brief" and ch["evidence"]["cleared_risk"] == ["P2"], ch["answer"][:160])
        src = post(f"/api/shift/workflows/{wid}/ask", {"question": "Where did these numbers come from?"}).json()
        check("12. data-source answer names the delivered files", "sales.csv" in src["answer"] and "2026-03-09" in src["answer"])
        ev = get(f"/api/shift/workflows/{wid}/evidence").json()
        check("13. evidence available with artifacts and lineage link", ev.get("artifact_status") == "available" and bool(ev.get("lineage_url")), f"{ev.get('artifact_status')} {ev.get('lineage_url')}")
        check("14. credentials never appeared in server log", "synthetic-test-key" not in (work / "server.log").read_text(errors="ignore"))
    finally:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
            proc.wait(timeout=20)
        except Exception:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
        provider.stop()
        for p in created_uploads:
            try:
                p.unlink()
            except OSError:
                pass
        log.close()
        failed = [n for n, ok in RESULTS if not ok]
        print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed.  (server log: {work / 'server.log'})")
        if not failed:
            shutil.rmtree(work, ignore_errors=True)
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
