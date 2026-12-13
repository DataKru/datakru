"""
Integration tests for DataKru Shift stockout workflow.

Uses an isolated SQLite database under tests/. Run from repo root:

    python -m unittest tests.test_shift_integration -v
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

_TEST_DB = REPO_ROOT / "tests" / "_shift_integration.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ.setdefault("SHIFT_LLM_DISABLED", "1")  # deterministic rules path; never a paid call from tests
os.environ["SHIFT_LLM_NO_LOCAL_ENV"] = "1"
os.environ["SHIFT_LLM_BUDGET_SHARED"] = "0"  # unit tests use the per-process spend counter only
if _TEST_DB.exists():
    _TEST_DB.unlink()

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.shift import ShiftRun, ShiftWorkflow  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.auth import create_access_token, get_password_hash  # noqa: E402

FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "shift"
GOAL = (
    "Use my sales and inventory files to show which products could run out "
    "in the next seven days. Tell me why each product is at risk."
)


def _bootstrap_users() -> tuple[User, User]:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        def ensure(username: str, email: str) -> User:
            existing = db.query(User).filter(User.username == username).first()
            if existing:
                db.expunge(existing)
                return existing
            user = User(
                username=username,
                email=email,
                hashed_password=get_password_hash("testpass"),
                full_name=username,
                is_active=True,
                is_admin=False,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            db.expunge(user)
            return user

        return ensure("shift_user_a", "shift_a@example.com"), ensure(
            "shift_user_b", "shift_b@example.com"
        )
    finally:
        db.close()


def _cookies(user: User) -> dict[str, str]:
    token = create_access_token(data={"sub": user.username})
    return {"session_token": token}


def _copy_fixture(user_id: int, fixture: str, dest_prefix: str) -> tuple[str, str]:
    upload = REPO_ROOT / "uploads" / f"user_{user_id}"
    upload.mkdir(parents=True, exist_ok=True)
    src = FIXTURE_DIR / f"fixture_{fixture.lower()}"
    sales_dest = upload / f"{dest_prefix}_sales.csv"
    inv_dest = upload / f"{dest_prefix}_inventory.csv"
    shutil.copy2(src / "sales.csv", sales_dest)
    shutil.copy2(src / "inventory.csv", inv_dest)
    return (
        str(sales_dest.relative_to(REPO_ROOT)).replace("\\", "/"),
        str(inv_dest.relative_to(REPO_ROOT)).replace("\\", "/"),
    )


class ShiftIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.chdir(REPO_ROOT)
        cls.user_a, cls.user_b = _bootstrap_users()
        cls.cookies_a = _cookies(cls.user_a)
        cls.cookies_b = _cookies(cls.user_b)
        cls.client = TestClient(app)
        with open(FIXTURE_DIR / "golden_brief_a.json", encoding="utf-8") as f:
            cls.golden = json.load(f)

    def test_page_requires_auth_redirect(self):
        response = self.client.get("/tools/shift", follow_redirects=False)
        self.assertIn(response.status_code, (302, 303, 401))

    def test_sample_to_brief_matches_golden(self):
        response = self.client.post(
            "/api/shift/workflows",
            json={"goal": GOAL, "use_samples": True, "as_of_date": "2026-03-07"},
            cookies=self.cookies_a,
        )
        self.assertEqual(response.status_code, 201, response.text)
        wf = response.json()
        workflow_id = wf["workflow_id"]

        propose = self.client.post(
            f"/api/shift/workflows/{workflow_id}/propose-mappings",
            cookies=self.cookies_a,
        )
        self.assertEqual(propose.status_code, 200, propose.text)
        body = propose.json()
        sales_map = {p["canonical"]: p["source_column"] for p in body["sales"] if p["source_column"]}
        inv_map = {p["canonical"]: p["source_column"] for p in body["inventory"] if p["source_column"]}

        confirm = self.client.post(
            f"/api/shift/workflows/{workflow_id}/confirm-mappings",
            json={
                "sales": sales_map,
                "inventory": inv_map,
                "lookback_days": 7,
                "risk_days": 7,
                "as_of_date": "2026-03-07",
            },
            cookies=self.cookies_a,
        )
        self.assertEqual(confirm.status_code, 200, confirm.text)

        quality = self.client.post(
            f"/api/shift/workflows/{workflow_id}/quality",
            cookies=self.cookies_a,
        )
        self.assertEqual(quality.status_code, 200, quality.text)
        self.assertIn("sales", quality.json())

        run = self.client.post(
            f"/api/shift/workflows/{workflow_id}/run",
            json={"run_async": False},
            cookies=self.cookies_a,
        )
        self.assertEqual(run.status_code, 201, run.text)
        self.assertEqual(run.json()["status"], "succeeded")

        brief = self.client.get(
            f"/api/shift/workflows/{workflow_id}/brief",
            cookies=self.cookies_a,
        )
        self.assertEqual(brief.status_code, 200, brief.text)
        payload = brief.json()
        at_risk = [r["product_id"] for r in payload["rows"] if r["at_risk"]]
        self.assertEqual(at_risk, self.golden["at_risk_product_ids"])
        by_id = {r["product_id"]: r for r in payload["rows"]}
        for pid, expected in self.golden["expected_rows"].items():
            self.assertEqual(by_id[pid]["sales_rate"], expected["sales_rate"], pid)
            self.assertEqual(by_id[pid]["days_remaining"], expected["days_remaining"], pid)
            self.assertEqual(by_id[pid]["incomplete"], expected["incomplete"], pid)

        evidence = self.client.get(
            f"/api/shift/workflows/{workflow_id}/evidence",
            cookies=self.cookies_a,
        )
        self.assertEqual(evidence.status_code, 200, evidence.text)
        self.assertTrue(evidence.json().get("job_id"))
        self.assertTrue(evidence.json().get("brief_artifact"))

        # Keep workflow id for dependent scenarios via attribute
        self.__class__._verified_workflow_id = workflow_id

    def test_fixture_b_alias_columns_after_confirm(self):
        sales_path, inv_path = _copy_fixture(self.user_a.id, "B", "shift_b")
        response = self.client.post(
            "/api/shift/workflows",
            json={
                "goal": GOAL,
                "sales_path": sales_path,
                "inventory_path": inv_path,
                "as_of_date": "2026-03-07",
            },
            cookies=self.cookies_a,
        )
        self.assertEqual(response.status_code, 201, response.text)
        workflow_id = response.json()["workflow_id"]

        # Explicit mapping for alias columns
        confirm = self.client.post(
            f"/api/shift/workflows/{workflow_id}/confirm-mappings",
            json={
                "sales": {
                    "product_id": "sku",
                    "sale_date": "txn_date",
                    "units_sold": "sold_qty",
                },
                "inventory": {
                    "product_id": "sku",
                    "stock_quantity": "qty_on_hand",
                    "inventory_as_of": "snapshot_date",
                },
                "as_of_date": "2026-03-07",
            },
            cookies=self.cookies_a,
        )
        self.assertEqual(confirm.status_code, 200, confirm.text)

        run = self.client.post(
            f"/api/shift/workflows/{workflow_id}/run",
            json={"run_async": False},
            cookies=self.cookies_a,
        )
        self.assertEqual(run.status_code, 201, run.text)
        self.assertEqual(run.json()["status"], "succeeded")
        brief = self.client.get(
            f"/api/shift/workflows/{workflow_id}/brief",
            cookies=self.cookies_a,
        ).json()
        at_risk = [r["product_id"] for r in brief["rows"] if r["at_risk"]]
        self.assertEqual(at_risk, ["P1", "P3"])

    def test_rerun_with_newer_inventory_changes_risk(self):
        sales_path, inv_path = _copy_fixture(self.user_a.id, "A", "shift_rerun_base")
        sales_d, inv_d = _copy_fixture(self.user_a.id, "D", "shift_rerun_d")
        create = self.client.post(
            "/api/shift/workflows",
            json={
                "goal": GOAL,
                "sales_path": sales_path,
                "inventory_path": inv_path,
                "as_of_date": "2026-03-07",
            },
            cookies=self.cookies_a,
        )
        workflow_id = create.json()["workflow_id"]
        self.client.post(
            f"/api/shift/workflows/{workflow_id}/confirm-mappings",
            json={
                "sales": {
                    "product_id": "product_id",
                    "sale_date": "sale_date",
                    "units_sold": "units_sold",
                },
                "inventory": {
                    "product_id": "product_id",
                    "stock_quantity": "stock_quantity",
                    "inventory_as_of": "inventory_as_of",
                },
                "as_of_date": "2026-03-07",
            },
            cookies=self.cookies_a,
        )
        first = self.client.post(
            f"/api/shift/workflows/{workflow_id}/run",
            json={"run_async": False},
            cookies=self.cookies_a,
        )
        self.assertEqual(first.json()["status"], "succeeded", first.text)

        # Day-2 inventory requires sales that cover the new as-of boundary (03-08).
        second = self.client.post(
            f"/api/shift/workflows/{workflow_id}/rerun",
            json={
                "inventory_path": inv_d,
                "sales_path": sales_d,
                "as_of_date": "2026-03-08",
                "run_async": False,
            },
            cookies=self.cookies_a,
        )
        self.assertEqual(second.status_code, 201, second.text)
        self.assertEqual(second.json()["status"], "succeeded", second.text)
        brief = self.client.get(
            f"/api/shift/workflows/{workflow_id}/brief",
            cookies=self.cookies_a,
        ).json()
        self.assertEqual(brief["as_of_date"], "2026-03-08")
        self.assertEqual(brief["diff"]["newly_at_risk"], ["P2"])
        self.assertEqual(brief["diff"]["cleared_risk"], ["P1"])
        self.assertEqual(brief["diff"]["still_at_risk"], ["P3"])

    def test_missing_column_fails_and_keeps_verified_brief(self):
        sales_path, inv_path = _copy_fixture(self.user_a.id, "A", "shift_stale_ok")
        _, inv_bad = _copy_fixture(self.user_a.id, "C", "shift_stale_bad")
        create = self.client.post(
            "/api/shift/workflows",
            json={
                "goal": GOAL,
                "sales_path": sales_path,
                "inventory_path": inv_path,
                "as_of_date": "2026-03-07",
            },
            cookies=self.cookies_a,
        )
        workflow_id = create.json()["workflow_id"]
        self.client.post(
            f"/api/shift/workflows/{workflow_id}/confirm-mappings",
            json={
                "sales": {
                    "product_id": "product_id",
                    "sale_date": "sale_date",
                    "units_sold": "units_sold",
                },
                "inventory": {
                    "product_id": "product_id",
                    "stock_quantity": "stock_quantity",
                    "inventory_as_of": "inventory_as_of",
                },
                "as_of_date": "2026-03-07",
            },
            cookies=self.cookies_a,
        )
        ok = self.client.post(
            f"/api/shift/workflows/{workflow_id}/run",
            json={"run_async": False},
            cookies=self.cookies_a,
        )
        self.assertEqual(ok.json()["status"], "succeeded")
        verified = self.client.get(
            f"/api/shift/workflows/{workflow_id}",
            cookies=self.cookies_a,
        ).json()
        verified_run = verified["last_verified_run_id"]
        self.assertTrue(verified_run)

        bad = self.client.post(
            f"/api/shift/workflows/{workflow_id}/rerun",
            json={"inventory_path": inv_bad, "run_async": False},
            cookies=self.cookies_a,
        )
        self.assertEqual(bad.status_code, 201, bad.text)
        self.assertEqual(bad.json()["status"], "failed")
        err = (bad.json().get("error_message") or "").lower()
        self.assertTrue("stock_quantity" in err or "mapped column" in err, err)

        wf = self.client.get(
            f"/api/shift/workflows/{workflow_id}",
            cookies=self.cookies_a,
        ).json()
        self.assertEqual(wf["status"], "stale")
        self.assertEqual(wf["last_verified_run_id"], verified_run)

        brief = self.client.get(
            f"/api/shift/workflows/{workflow_id}/brief",
            cookies=self.cookies_a,
        ).json()
        self.assertTrue(brief["stale"])
        self.assertTrue(any(r["at_risk"] for r in brief["rows"]))
        self.assertEqual(brief["run_id"], verified_run)

    def test_customer_files_infer_as_of_and_resume(self):
        sales_path, inv_path = _copy_fixture(self.user_a.id, "A", "shift_infer")
        create = self.client.post(
            "/api/shift/workflows",
            json={
                "goal": GOAL,
                "sales_path": sales_path,
                "inventory_path": inv_path,
            },
            cookies=self.cookies_a,
        )
        self.assertEqual(create.status_code, 201, create.text)
        wf = create.json()
        self.assertEqual(wf["as_of_date"], "2026-03-07")
        workflow_id = wf["workflow_id"]

        confirm = self.client.post(
            f"/api/shift/workflows/{workflow_id}/confirm-mappings",
            json={
                "sales": {
                    "product_id": "product_id",
                    "sale_date": "sale_date",
                    "units_sold": "units_sold",
                },
                "inventory": {
                    "product_id": "product_id",
                    "stock_quantity": "stock_quantity",
                    "inventory_as_of": "inventory_as_of",
                },
            },
            cookies=self.cookies_a,
        )
        self.assertEqual(confirm.status_code, 200, confirm.text)

        quality = self.client.post(
            f"/api/shift/workflows/{workflow_id}/quality",
            cookies=self.cookies_a,
        )
        self.assertEqual(quality.status_code, 200, quality.text)
        self.assertIn("summary", quality.json())
        self.assertIn("headline", quality.json()["summary"])

        run = self.client.post(
            f"/api/shift/workflows/{workflow_id}/run",
            json={"run_async": False},
            cookies=self.cookies_a,
        )
        self.assertEqual(run.json()["status"], "succeeded", run.text)

        resume = self.client.get(
            f"/api/shift/workflows/{workflow_id}/resume",
            cookies=self.cookies_a,
        )
        self.assertEqual(resume.status_code, 200, resume.text)
        body = resume.json()
        self.assertEqual(body["workflow"]["workflow_id"], workflow_id)
        self.assertEqual(body["workflow"]["ui_step"], "brief")
        self.assertIsNotNone(body["brief"])
        self.assertTrue(body["brief"]["rows"])
        self.assertIsNotNone(body["evidence"])
        self.assertIn("job_id", body["evidence"])
        self.assertIn("file_name_b=", body["evidence"]["lineage_url"])

        denied_resume = self.client.get(
            f"/api/shift/workflows/{workflow_id}/resume",
            cookies=self.cookies_b,
        )
        self.assertEqual(denied_resume.status_code, 404)

    def test_duplicate_run_rejected_while_pending(self):
        import uuid

        from app.database import SessionLocal
        from app.models.shift import ShiftRun

        sales_path, inv_path = _copy_fixture(self.user_a.id, "A", "shift_dup")
        create = self.client.post(
            "/api/shift/workflows",
            json={
                "goal": GOAL,
                "sales_path": sales_path,
                "inventory_path": inv_path,
                "as_of_date": "2026-03-07",
            },
            cookies=self.cookies_a,
        )
        workflow_id = create.json()["workflow_id"]
        self.client.post(
            f"/api/shift/workflows/{workflow_id}/confirm-mappings",
            json={
                "sales": {
                    "product_id": "product_id",
                    "sale_date": "sale_date",
                    "units_sold": "units_sold",
                },
                "inventory": {
                    "product_id": "product_id",
                    "stock_quantity": "stock_quantity",
                    "inventory_as_of": "inventory_as_of",
                },
                "as_of_date": "2026-03-07",
            },
            cookies=self.cookies_a,
        )
        # Seed an in-flight run (TestClient finishes BackgroundTasks too quickly to race).
        db = SessionLocal()
        try:
            db.add(
                ShiftRun(
                    run_id=str(uuid.uuid4()),
                    workflow_id=workflow_id,
                    user_id=self.user_a.id,
                    sales_path=sales_path,
                    inventory_path=inv_path,
                    status="running",
                )
            )
            db.commit()
        finally:
            db.close()
        second = self.client.post(
            f"/api/shift/workflows/{workflow_id}/run",
            json={"run_async": True},
            cookies=self.cookies_a,
        )
        self.assertEqual(second.status_code, 400, second.text)
        self.assertIn("already in progress", second.json()["detail"].lower())

    def test_other_account_cannot_access(self):
        sales_path, inv_path = _copy_fixture(self.user_a.id, "A", "shift_acl")
        create = self.client.post(
            "/api/shift/workflows",
            json={
                "goal": GOAL,
                "sales_path": sales_path,
                "inventory_path": inv_path,
                "as_of_date": "2026-03-07",
            },
            cookies=self.cookies_a,
        )
        workflow_id = create.json()["workflow_id"]

        denied = self.client.get(
            f"/api/shift/workflows/{workflow_id}",
            cookies=self.cookies_b,
        )
        self.assertEqual(denied.status_code, 404)

        denied_brief = self.client.get(
            f"/api/shift/workflows/{workflow_id}/brief",
            cookies=self.cookies_b,
        )
        self.assertEqual(denied_brief.status_code, 404)

        denied_run = self.client.post(
            f"/api/shift/workflows/{workflow_id}/run",
            json={"run_async": False},
            cookies=self.cookies_b,
        )
        self.assertEqual(denied_run.status_code, 404)

        # Cannot inspect another user's upload path
        foreign = self.client.get(
            f"/api/shift/inspect?file_path={sales_path}",
            cookies=self.cookies_b,
        )
        self.assertEqual(foreign.status_code, 403)


if __name__ == "__main__":
    unittest.main()
