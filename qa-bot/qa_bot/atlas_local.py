"""In-process Atlas QA — no deploy required.

Runs the same checks a QA engineer would: pack → refresh → ask starters →
consent filter → job type. Uses FastAPI TestClient against the local app.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

from qa_bot.models import RunReport, StepResult, StepStatus

STARTERS = [
    "Who owns an aging bike and recently looked at a newer model?",
    "Who keeps viewing a model we have in stock nearby?",
    "Who asked about a loan and still has no closed deal?",
]


def run_atlas_local(report: RunReport) -> None:
    repo = Path(__file__).resolve().parents[2]
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))

    tmp_db = Path(tempfile.mkdtemp(prefix="atlas_qa_")) / "atlas_qa.sqlite"
    os.environ["DATABASE_URL"] = f"sqlite:///{tmp_db}"

    # Import after DATABASE_URL so the app binds to the temp DB.
    from fastapi.testclient import TestClient

    from app.database import Base, SessionLocal, engine
    from app.main import app
    from app.models.user import User
    from app.services.auth import create_access_token, get_password_hash

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        user = User(
            username="atlas_qa_bot",
            email="atlas_qa_bot@example.com",
            hashed_password=get_password_hash("qa-pass"),
            full_name="Atlas QA Bot",
            is_active=True,
            is_admin=False,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        user_id = user.id
        username = user.username
    finally:
        db.close()

    cookies = {"session_token": create_access_token(data={"sub": username})}
    out_dir = repo / "output" / f"user_{user_id}" / "atlas"
    if out_dir.exists():
        shutil.rmtree(out_dir)

    client = TestClient(app)

    def ok(sid: str, detail: str) -> None:
        report.steps.append(StepResult(sid, "atlas_local", StepStatus.PASS, detail))

    def fail(sid: str, detail: str, data=None) -> None:
        report.steps.append(StepResult(sid, "atlas_local", StepStatus.FAIL, detail, data or {}))

    # Unauthenticated pack
    r = client.get("/api/atlas/pack")
    if r.status_code == 401:
        ok("atlas_auth_required", "Unauthenticated pack → 401")
    else:
        fail("atlas_auth_required", f"Expected 401, got {r.status_code}")

    r = client.get("/api/atlas/pack", cookies=cookies)
    if r.status_code == 200 and len(r.json().get("starters") or []) == 3:
        ok("atlas_pack", "auto_v0 pack + 3 starters")
    else:
        fail("atlas_pack", f"pack failed: {r.status_code} {r.text[:300]}")
        return

    r = client.post(
        "/api/atlas/refresh",
        cookies=cookies,
        json={"use_synthetic": True, "run_async": False},
    )
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code == 200 and body.get("status") == "succeeded":
        summary = body.get("result_summary") or {}
        ok(
            "atlas_refresh",
            f"nodes={summary.get('node_count')} edges={summary.get('edge_count')} "
            f"leads={summary.get('lead_count')}",
        )
    else:
        fail("atlas_refresh", f"refresh failed: {r.status_code} {r.text[:400]}", body)
        return

    r = client.get("/api/atlas/status", cookies=cookies)
    if r.status_code == 200 and r.json().get("ready"):
        ok("atlas_status", "store ready after refresh")
    else:
        fail("atlas_status", f"not ready: {r.text[:300]}")

    for i, starter in enumerate(STARTERS, start=1):
        passes = 0
        last_body = None
        for _ in range(5):
            r = client.post("/api/atlas/ask", cookies=cookies, json={"question": starter})
            last_body = r.json() if r.status_code == 200 else {"http": r.status_code, "text": r.text[:200]}
            if (
                r.status_code == 200
                and last_body.get("status") == "ok"
                and last_body.get("lead_count", 0) > 0
                and last_body["leads"][0].get("evidence_path")
            ):
                passes += 1
        sid = f"atlas_starter_{i}"
        if passes >= 4:
            ok(sid, f"{passes}/5 — {starter[:48]}")
        else:
            fail(sid, f"{passes}/5 failed reliability bar", {"starter": starter, "last": last_body})

    for motif_id in ("replacement_cycle", "stock_match", "finance_ready"):
        r = client.get(f"/api/atlas/motifs/{motif_id}", cookies=cookies)
        people = {lead["person_id"] for lead in (r.json().get("leads") or [])} if r.status_code == 200 else set()
        if r.status_code == 200 and "person_no_consent" not in people:
            ok(f"atlas_consent_{motif_id}", "no consent-false leads")
        else:
            fail(f"atlas_consent_{motif_id}", f"consent leak or HTTP {r.status_code}", {"people": list(people)})

    r = client.post(
        "/api/atlas/ask",
        cookies=cookies,
        json={"question": "Show me fraud rings across dealers"},
    )
    if r.status_code == 200 and r.json().get("status") == "rephrase":
        ok("atlas_rephrase", "unknown free-text asks to rephrase")
    else:
        fail("atlas_rephrase", f"expected rephrase, got {r.text[:300]}")

    r = client.post(
        "/api/jobs",
        cookies=cookies,
        json={"job_type": "atlas_refresh", "parameters": {"use_synthetic": True}, "run_async": False},
    )
    if r.status_code == 201 and r.json().get("status") == "succeeded":
        ok("atlas_job_type", "jobs API accepts atlas_refresh")
    else:
        fail("atlas_job_type", f"job failed: {r.status_code} {r.text[:300]}")
