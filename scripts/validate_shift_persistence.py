#!/usr/bin/env python3
"""Production-like persistence validation for Shift (no Docker or cluster needed).

It builds a fresh "container filesystem" from the release image context (the files `docker build`
would copy, see scripts/verify_image_context.py), mounts a separate "volume" for uploads/output/reports/
lineage and the database, starts the real server, and walks the full Shift flow. Then it throws the
container away, builds a new one on the same volume, and checks everything again. A second pass
replaces the container WITHOUT the output mount (the original bug) to show the recovery path.

Usage:  .venv/bin/python scripts/validate_shift_persistence.py [--keep]
Exit code 0 = every check passed. Uses http://127.0.0.1:8011 and /tmp/dk_release_sim.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import verify_image_context  # noqa: E402

SIM = Path("/tmp/dk_release_sim")
VOLUME = SIM / "volume"
PORT = 8011
BASE = f"http://127.0.0.1:{PORT}"
PY = str(REPO / ".venv" / "bin" / "python")
RESULTS: list[tuple[str, bool]] = []
GOAL = "Every morning, use my sales and inventory data to tell me which products could run out in the next seven days."


def check(name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append((name, bool(ok)))
    print(("PASS  " if ok else "FAIL  ") + name + (f"  :: {detail[:220]}" if detail else ""), flush=True)
    return bool(ok)


def wait_for(fn, timeout=60.0, step=0.5):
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


# -- "image" and "container" ---------------------------------------------------------------------
def build_image() -> Path:
    image = SIM / "image"
    shutil.rmtree(image, ignore_errors=True)
    for rel in verify_image_context.build_context():
        dest = image / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / rel, dest)
    return image


def new_container(name: str, image: Path, *, mount_output: bool) -> Path:
    """A fresh container filesystem; only the mounted paths survive container replacement."""
    root = SIM / "containers" / name / "app"
    shutil.rmtree(root.parent, ignore_errors=True)
    shutil.copytree(image, root)
    for sub in ("output", "uploads", "lineage_data", "reports"):
        (VOLUME / sub).mkdir(parents=True, exist_ok=True)
    # /app/uploads is always on the volume. /app/output and /app/static/reports are the new mounts.
    shutil.rmtree(root / "uploads", ignore_errors=True)
    os.symlink(VOLUME / "uploads", root / "uploads")
    if mount_output:
        shutil.rmtree(root / "output", ignore_errors=True)
        os.symlink(VOLUME / "output", root / "output")
        shutil.rmtree(root / "static" / "reports", ignore_errors=True)
        os.symlink(VOLUME / "reports", root / "static" / "reports")
    else:
        (root / "output").mkdir(exist_ok=True)
        (root / "static" / "reports").mkdir(parents=True, exist_ok=True)
    return root


def env_for() -> dict:
    env = dict(os.environ)
    env.update(
        {
            "DATABASE_URL": f"sqlite:///{VOLUME / 'app.db'}",
            "LINEAGE_STORAGE_PATH": str(VOLUME / "lineage_data"),
            "SHIFT_LLM_DISABLED": "1",
            "SHIFT_LLM_NO_LOCAL_ENV": "1",
            "SHIFT_SCHEDULER_POLL_SECONDS": "2",
            "PYTHONPATH": "",
        }
    )
    env.pop("REDIS_URL", None)
    return env


def start_server(root: Path) -> subprocess.Popen:
    log = open(root.parent / "server.log", "w")
    proc = subprocess.Popen(
        [PY, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=root,
        env={**env_for(), "PYTHONPATH": str(root)},
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    ok = wait_for(lambda: requests.get(f"{BASE}/health", timeout=2).status_code == 200, timeout=90)
    if not ok:
        raise SystemExit(f"server did not start; see {root.parent / 'server.log'}")
    return proc


def stop_server(proc: subprocess.Popen) -> None:
    try:
        os.killpg(proc.pid, signal.SIGTERM)
        proc.wait(timeout=20)
    except Exception:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except Exception:
            pass


# -- data ----------------------------------------------------------------------------------------
def custom_sales(last_day: int) -> str:
    rows = ["product_id,sale_date,units_sold"]
    rates = {"SKU-ALPHA": 9, "SKU-BRAVO": 4, "SKU-CHARLIE": 6, "SKU-DELTA": 2}
    for sku, rate in rates.items():
        for day in range(1, last_day + 1):
            rows.append(f"{sku},2026-03-{day:02d},{rate + (day % 3)}")
    return "\n".join(rows) + "\n"


def custom_inventory(day: int, scale: float) -> str:
    stock = {"SKU-ALPHA": 60, "SKU-BRAVO": 120, "SKU-CHARLIE": 30, "SKU-DELTA": 90}
    rows = ["product_id,stock_quantity,inventory_as_of"]
    for sku, qty in stock.items():
        rows.append(f"{sku},{int(qty * scale)},2026-03-{day:02d}")
    return "\n".join(rows) + "\n"


# -- api -----------------------------------------------------------------------------------------
class Api:
    def __init__(self, token: str):
        self.s = requests.Session()
        self.s.cookies.set("session_token", token)

    def get(self, path, **kw):
        return self.s.get(BASE + path, timeout=60, **kw)

    def post(self, path, body=None, **kw):
        if body is not None:
            kw["json"] = body
        return self.s.post(BASE + path, timeout=120, **kw)


def make_user_token(username: str) -> str:
    code = (
        "from app.database import Base, SessionLocal, engine\n"
        "import app.main\n"
        "from app.models.user import User\n"
        "from app.services.auth import create_access_token, get_password_hash\n"
        "Base.metadata.create_all(bind=engine)\n"
        "db = SessionLocal()\n"
        f"u = db.query(User).filter(User.username == {username!r}).first()\n"
        "if not u:\n"
        f"    u = User(username={username!r}, email={username + '@example.com'!r}, hashed_password=get_password_hash('pw-sim-1'),\n"
        "             full_name='Sim', is_active=True, is_admin=False)\n"
        "    db.add(u); db.commit()\n"
        f"print('TOKEN=' + create_access_token(data={{'sub': {username!r}}}))\n"
    )
    root = SIM / "containers" / "boot" / "app"
    out = subprocess.run(
        [PY, "-c", code],
        cwd=root,
        env={**env_for(), "PYTHONPATH": str(root), "SHIFT_SCHEDULER_DISABLED": "1"},
        capture_output=True,
        text=True,
        timeout=120,
    )
    for line in out.stdout.splitlines():
        if line.startswith("TOKEN="):
            return line.split("=", 1)[1]
    raise SystemExit("could not create the validation user:\n" + out.stderr[-1500:])


def upload(api: Api, name: str, content: str) -> str:
    resp = api.post("/api/ingestion/upload-file", files={"file": (name, content.encode(), "text/csv")})
    resp.raise_for_status()
    data = resp.json()
    return data.get("file_path") or data.get("path")


def live(api: Api, wid: str) -> dict:
    return api.get(f"/api/shift/workflows/{wid}/live").json()


def explore(api: Api, path: str, kind="basic"):
    return api.post("/api/eda/run-eda", {"file_path": path, "analysis_types": [kind]})


# -- scenario ------------------------------------------------------------------------------------
def scenario(image: Path, *, mount_output: bool, label: str) -> None:
    print(f"\n=== {label} ===", flush=True)
    c1 = new_container(f"{label}-1", image, mount_output=mount_output)
    proc = start_server(c1)
    try:
        api = Api(TOKEN)
        sales = upload(api, "sales.csv", custom_sales(7))
        inventory = upload(api, "inventory.csv", custom_inventory(7, 1.0))
        check(f"[{label}] custom CSVs uploaded", sales and inventory, f"{sales} {inventory}")
        act = api.post(
            "/api/shift/agent/activate",
            {
                "instruction": GOAL,
                "sales_path": sales,
                "inventory_path": inventory,
                "schedule_type": "interval",
                "interval_seconds": 15,
                "run_now": True,
                "run_async": False,
            },
        )
        check(f"[{label}] Shift workflow activated", act.status_code == 200, act.text[:200])
        body = act.json()
        wid, first_run = body["workflow_id"], body["brief"]["run_id"]
        brief = api.get(f"/api/shift/workflows/{wid}/brief").json()
        check(f"[{label}] verified brief generated", bool(brief.get("rows")) and brief.get("status") != "failed")
        ev = api.get(f"/api/shift/workflows/{wid}/evidence").json()
        brief_csv = ev.get("brief_csv")
        check(f"[{label}] evidence opens, artifacts available", ev.get("artifact_status") == "available", str(ev.get("artifact_status")))
        check(f"[{label}] Basic EDA on the brief", explore(api, brief_csv).status_code == 200)
        original_csv = (c1 / brief_csv).read_bytes()

        # A watch and the lineage run to compare after replacement.
        proposal = api.post(
            f"/api/shift/workflows/{wid}/ask",
            {"question": "Tell me when SKU-ALPHA gets back to seven days of cover."},
        ).json()
        watch = api.post(
            f"/api/shift/workflows/{wid}/ask",
            {
                "question": "Tell me when SKU-ALPHA gets back to seven days of cover.",
                "approve_watch": True,
                "proposal_id": (proposal.get("proposal") or {}).get("proposal_id"),
                "watch_product_id": "SKU-ALPHA",
                "watch_threshold_days": 7,
            },
        )
        check(f"[{label}] watch approved", watch.status_code == 200, watch.text[:160])

        # ---- container replacement: new filesystem, same volume and database ----
        stop_server(proc)
        shutil.rmtree(c1.parent)
        c2 = new_container(f"{label}-2", image, mount_output=mount_output)
        check(
            f"[{label}] new container has {'the persisted' if mount_output else 'no'} output files",
            (c2 / brief_csv).exists() == mount_output,
            f"present={(c2 / brief_csv).exists()}",
        )
        proc = start_server(c2)
        api = Api(TOKEN)

        resume = api.get(f"/api/shift/workflows/{wid}/resume")
        check(f"[{label}] saved workflow reopens", resume.status_code == 200 and resume.json().get("schedule"), str(resume.status_code))
        hist = api.get(f"/api/shift/workflows/{wid}/brief?run_id={first_run}")
        check(f"[{label}] historical brief opens", hist.status_code == 200 and bool(hist.json().get("rows")))
        ev2 = api.get(f"/api/shift/workflows/{wid}/evidence?run_id={first_run}").json()
        expected = "available" if mount_output else "recovered"
        how = "available" if mount_output else "recovered from the database"
        check(
            f"[{label}] evidence artifact_status after replacement ({how})",
            ev2.get("artifact_status") in ((expected,) if mount_output else ("recovered", "available")),
            str(ev2.get("artifact_status")),
        )
        again = explore(api, brief_csv)
        check(f"[{label}] Basic EDA again after replacement (no 500)", again.status_code == 200, f"{again.status_code} {again.text[:120]}")
        check(f"[{label}] brief.csv identical to the original", (c2 / brief_csv).read_bytes() == original_csv)
        for name in ("brief.json", "quality.json"):
            check(f"[{label}] {name} present", (c2 / brief_csv).parent.joinpath(name).exists())

        # Missing/foreign paths give clear 4xx, never 500.
        gone = explore(api, brief_csv.replace("brief.csv", "missing.csv"))
        check(f"[{label}] unknown file -> 404 with message", gone.status_code == 404 and "detail" in gone.json(), str(gone.status_code))

        # ---- deliver new data, scheduled processing, watch evaluation ----
        deliver = api.post(
            f"/api/shift/workflows/{wid}/deliver",
            files={
                "sales": ("sales.csv", custom_sales(8).encode(), "text/csv"),
                "inventory": ("inventory.csv", custom_inventory(8, 3.0).encode(), "text/csv"),
            },
        )
        check(f"[{label}] new data delivered", deliver.status_code == 200, deliver.text[:200])

        def new_verified():
            state = live(api, wid)
            run = state.get("last_verified_run_id")
            return run if run and run != first_run else None

        new_run = wait_for(new_verified, timeout=90)
        check(f"[{label}] scheduler processed the delivery into a new verified brief", bool(new_run), json.dumps(live(api, wid))[:240])
        if new_run:
            ev3 = api.get(f"/api/shift/workflows/{wid}/evidence?run_id={new_run}").json()
            check(f"[{label}] new run artifacts available", ev3.get("artifact_status") == "available", str(ev3.get("artifact_status")))
            check(f"[{label}] Basic EDA on the new brief", explore(api, ev3["brief_csv"]).status_code == 200)
            notes = live(api, wid).get("notifications") or []
            blob = json.dumps(notes)
            check(
                f"[{label}] watch was evaluated against the new data (notification raised)",
                any(n.get("product_id") == "SKU-ALPHA" for n in notes),
                blob[:200],
            )
            old_again = api.get(f"/api/shift/workflows/{wid}/evidence?run_id={first_run}").json()
            check(f"[{label}] historical evidence still accessible", old_again.get("artifact_status") in ("available", "recovered"))
    finally:
        stop_server(proc)

    if mount_output:
        # Worker-generated artifact read by the API, on separate container filesystems sharing the volume.
        worker_check(image, wid)


def worker_check(image: Path, _wid: str) -> None:
    print("\n=== worker -> API ===", flush=True)
    api_root = new_container("api-w", image, mount_output=True)
    worker_root = new_container("worker-w", image, mount_output=True)
    proc = start_server(api_root)
    try:
        api = Api(TOKEN)
        sales = upload(api, "sales.csv", custom_sales(7))
        inventory = upload(api, "inventory.csv", custom_inventory(7, 1.0))
        act = api.post(
            "/api/shift/agent/activate",
            {
                "instruction": GOAL,
                "sales_path": sales,
                "inventory_path": inventory,
                "schedule_type": "interval",
                "interval_seconds": 3600,
                "run_now": False,
            },
        )
        wid = act.json().get("workflow_id")
        check("[worker] workflow activated without running", act.status_code == 200 and wid, act.text[:160])
        prep = (
            "from app.database import SessionLocal\n"
            "import app.main\n"
            "from app.services.shift import tools as t\n"
            "db = SessionLocal()\n"
            f"wf = t.get_workflow_for_user(db, {wid!r}, 1)\n"
            "class Rec:\n"
            "    def add_task(self, *a, **k): pass\n"
            "run, job = t.build_and_run_stockout(db, 1, wf, background_tasks=Rec(), run_async=True)\n"
            "print('IDS', run.run_id, job.job_id)\n"
        )
        env_api = {**env_for(), "PYTHONPATH": str(api_root), "SHIFT_SCHEDULER_DISABLED": "1"}
        out = subprocess.run([PY, "-c", prep], cwd=api_root, env=env_api, capture_output=True, text=True, timeout=120)
        ids = next((ln for ln in out.stdout.splitlines() if ln.startswith("IDS ")), None)
        if not check("[worker] API enqueued a job", bool(ids), out.stderr[-400:]):
            return
        _, run_id, job_id = ids.split()
        env_worker = {**env_for(), "PYTHONPATH": str(worker_root), "SHIFT_SCHEDULER_DISABLED": "1"}
        done = subprocess.run(
            [PY, "-c", f"from app.services.job_runner import run_job_by_id; run_job_by_id({job_id!r})"],
            cwd=worker_root,
            env=env_worker,
            capture_output=True,
            text=True,
            timeout=180,
        )
        check("[worker] separate worker container executed the job", done.returncode == 0, done.stderr[-300:])
        live(api, wid)
        ev = api.get(f"/api/shift/workflows/{wid}/evidence?run_id={run_id}").json()
        check("[worker] API sees the worker's artifacts", ev.get("artifact_status") == "available", str(ev.get("artifact_status")))
        csv = ev.get("brief_csv")
        check("[worker] file is in the API container through the shared volume", bool(csv) and (api_root / csv).exists())
        check("[worker] worker wrote to the same volume path the API reads", bool(csv) and (worker_root / csv).resolve() == (api_root / csv).resolve())
        check("[worker] Basic EDA on the worker-generated brief", bool(csv) and explore(api, csv).status_code == 200)
    finally:
        stop_server(proc)


TOKEN = ""


def main() -> int:
    global TOKEN
    keep = "--keep" in sys.argv
    shutil.rmtree(SIM, ignore_errors=True)
    VOLUME.mkdir(parents=True)
    image = build_image()
    print(f"Release image context: {sum(1 for _ in image.rglob('*') if _.is_file())} files "
          f"(no local DBs/venv/uploads/output: {not any(image.rglob('*.db'))})")
    check("image contains no local databases", not any(image.rglob("*.db")) and not any(image.rglob("*.sqlite")))
    check("image keeps public demo datasets", (image / "static/demo/shift/fixture_a/sales.csv").exists())
    boot = new_container("boot", image, mount_output=True)
    TOKEN = make_user_token("sim_release")
    _ = boot
    scenario(image, mount_output=True, label="persistent output")
    scenario(image, mount_output=False, label="legacy: output on container fs")
    failed = [n for n, ok in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} checks passed")
    for name in failed:
        print("FAILED:", name)
    if not keep:
        shutil.rmtree(SIM, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
