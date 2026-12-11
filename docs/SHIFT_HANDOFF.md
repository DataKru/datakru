# DataKru Shift (stockout v1) — handoff

## What was added

Shift is a guided agent surface at `/tools/shift` and `/api/shift`. For the first release it supports one outcome: use sales + inventory files to rank products that could run out within seven days, with plain-language explanations grounded in calculated values.

### Seamless upload → tomorrow’s refresh (this pass)

| Capability | Behavior |
|------------|----------|
| In-Shift upload | Reuses `/api/ingestion/upload-file`; auto-selects the uploaded file and keeps the current step |
| Plain mappings | Labels + proposed source columns; user can correct before run |
| Quality summary | Passed / needs attention / coverage + expandable raw details |
| Progress + dedupe | Busy state while jobs run; rejects duplicate run while one is pending/running |
| As-of dates | Fixed demo date **only** for bundled samples; customer files infer from inventory snapshot (ask when unclear) |
| Refresh | Primary **Refresh with new data** on a completed brief; recomputes lookback; shows newly at-risk / cleared |
| Recent + resume | Recent workflows list; reopen restores inputs, mappings, job, last verified brief |
| Evidence | Job / lineage (both inputs) / explore links; text-safe rendering; ownership on workflows/runs/paths |
| Stale retention | Failed/incompatible refresh keeps last verified brief + recovery action |

### Shift additions

| Piece | Path |
|-------|------|
| ORM | `app/models/shift.py` (`ShiftWorkflow`, `ShiftRun`) |
| Schemas | `app/schemas/shift.py` |
| API | `app/routers/shift.py` → `/api/shift` |
| Tools / planner / metrics / dates / quality_summary / executor | `app/services/shift/` |
| Job type | `shift_stockout` in `app/schemas/job.py` + `app/services/job_runner.py` |
| Path ownership helper | `app/utils/user_paths.py` |
| UI | `templates/tools/shift.html`, `static/js/shift_ui.js`, nav in `templates/tools/base.html` |
| Fixtures | `tests/fixtures/shift/`, `static/demo/shift/` |
| Migration | `migrations/create_shift_tables.py` |
| Tests | `tests/test_shift_unit.py`, `tests/test_shift_dates.py`, `tests/test_shift_integration.py` |

Tables are also created via `Base.metadata.create_all` on app startup (model imported in `app/main.py`).

## DataKru services reused

- **Ingestion / uploads** — per-user `uploads/user_{id}/`; sample CSVs copied into that folder; Shift UI upload uses the shared uploader
- **Quality** — `DataQualityChecker` completeness + uniqueness reporting (summarized for Shift)
- **Standardization** — `DataStandardizationChecker` (trim + date formats)
- **Mapping** — column rename to canonical Shift fields (`DataMapping` / explicit assign)
- **Jobs** — `JobService`, `schedule_job` / `run_job_by_id`, artifacts + logs
- **Lineage** — `DataKruLineageTracker.track_data_transformation` / complete / fail
- **Explore / Lineage UI** — evidence links to `/tools/eda`, `/tools/jobs?job_id=…`, `/tools/lineage?run_id=&file_name=&file_name_b=`
- **Auth / fair use** — cookie session + `check_job_create_allowed`

## Gaps (documented)

- **Transform / pipeline** remain single-DataFrame; multi-file join/aggregate lives in `shift_stockout_executor` (pandas), not `config/master.yaml`.
- **Models/dbt** not used for this workflow (no selected-input seed API).
- Legacy quality/pipeline HTTP routes still accept weakly checked paths; Shift enforces `resolve_user_upload`.
- Atlas is not required for stockout; optional enrichment can come later.
- Lineage deep link opens the producing run + both input filenames and shows a note for the second file; the lineage graph search itself is still single-file and may show “No lineage data” if Marquez has not indexed the run yet.
- Explore deep link works when a `brief.csv` artifact exists for that run.

## Launch branch

- **Fallback (locked):** tag `shift-stockout-fallback` → commit `d927aff` on `feat/shift-stockout-launch`
  - Redeploy: `git checkout shift-stockout-fallback &&` restart uvicorn `app.main:app`
- **Continuous candidate:** `feat/shift-continuous-pilot` (agent activation + inbox schedule poller)
- Local preview: `http://127.0.0.1:8000/tools/shift`
- Demo login: `shift_demo` / `shift123`
- Unattended input path: `uploads/user_{id}/shift_inbox/{workflow_id}/sales.csv` + `inventory.csv`
- UI delivery: **Deliver new data** / **Load next-day sample** (queues the pair; does not Run now)
- Schedule modes: **Daily** (cron from instruction time + timezone) or **Demo interval**
- Interpreter: configured OpenAI-compatible model when key available; rules fallback recorded without raw provider errors

## Tests run

```bash
cd dataengineeringapp
.venv/bin/python -m unittest tests.test_shift_unit tests.test_shift_dates tests.test_shift_integration tests.test_shift_continuous -v
```

31 tests: mapping/metrics/planner/path units; date inference + coverage; mixed-date inventory; sample→golden brief; alias fixture B; inventory rerun diff; missing-column stale brief; resume; duplicate-run guard; cross-account denial; continuous activate/tools; daily 9 AM IST next-run; deliver-sample without run-now; missing-inbox block/recover; previous-run brief.

## Demo steps

### 1. Initial run (sample → ranked brief)

1. Sign in and open **Tools → Shift** (`/tools/shift`).
2. Keep the default stockout goal (or paste it).
3. Click **Use sample CSVs**, then **Confirm mappings** (canonical names auto-proposed).
4. Review the quality **summary** (details expandable), click **Run stockout pipeline**.
5. Expect at-risk products **P1** and **P3** (5 days of cover each). Evidence links show job, quality artifact, lineage/EDA.

### 2. Updated inventory (same saved workflow)

1. On the brief, use **Refresh with new data** with fixture D inventory (`tests/fixtures/shift/fixture_d/inventory.csv`).
2. As-of should move to **2026-03-08**; lookback recomputes.
3. Diff should show **P2 newly at risk**, **P1 cleared**, **P3 still at risk**.

### 3. Failure / stale brief

1. After a successful run, refresh with fixture C inventory (missing `stock_quantity`).
2. Job fails with a clear missing-column error.
3. Workflow status becomes **stale**; previous verified brief remains available with a stale banner and recovery action.

### 4. Resume tomorrow

1. Open **Recent workflows** or reload `/tools/shift?workflow_id=…`.
2. Inputs, approved mappings, latest job, and last verified brief restore.
3. Use **Refresh with new data** as the primary next action.

## Math (fixture A, as-of 2026-03-07, lookback 7)

| Product | Window units | Rate / day | Stock | Days left | Flag |
|---------|--------------|------------|-------|-----------|------|
| P1 | 14 | 2.0 | 10 | 5.0 | at risk |
| P2 | 7 | 1.0 | 20 | 20.0 | ok |
| P3 | 21 | 3.0 | 15 | 5.0 | at risk |
| P4 | (none) | — | 5 | — | incomplete (missing sales) |
| P5 | 0 | 0.0 | 50 | — | incomplete (zero sales ≠ missing) |
