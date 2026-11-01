# DataKru data agent — status, gaps, and roadmap

North star: a **data-engineering-first agent** so non-coders can run governed pipelines, while power users keep deterministic control. Longer term, a **specialized SLM** (not a general chatbot) should handle language, planning, and coaching; **execution stays in code** (FastAPI tools, YAML pipelines, lineage, jobs).

**Inspiration (product shape, not a clone):** [Agentic Data Engineering with Genie Code and Lakeflow](https://www.databricks.com/blog/agentic-data-engineering-genie-code-and-lakeflow) — natural language across **discover → build → orchestrate → monitor → debug**, with **human review before apply**, governance, and extension via **tools/skills/MCP**. DataKru targets teams without a full Databricks lakehouse; the same lifecycle applies on a smaller, open stack.

---

## How the layers fit

| Layer | Role today | Future SLM role |
|--------|------------|-----------------|
| **Deterministic DE** | Ingest, quality, standardize, map, transform, pipeline, EDA | Never replaces this; SLM proposes **tool calls** only |
| **Orchestration & ops** | Manual runs, K8s deploy, partial testing schedules | Jobs, retries, schedules, failure triage |
| **Catalog & lineage** | OpenLineage + Marquez integration | “Search assets, trace flow” like Genie’s catalog-aware discovery |
| **Agent surface** | Dashboard Assistant + voice microservice | Multi-turn agent mode, specialist modules |
| **Speech** | faster-whisper ASR (optional) | Same ASR; SLM handles intent after text |
| **MLOps / training** | Not in product yet | SLM + tools for train/eval/register/deploy (Phase 4+) |

**Principle:** SLM for **language, planning, summaries, and structured proposals**; **pandas/SQL/pipeline code** for mutations and metrics.

---

## Part 1 — Deterministic data engineering (core platform)

### Done

- **Ingestion API** — upload and read CSV, Excel, Parquet, JSON; encoding detection; auth on primary paths (`app/routers/ingestion.py`).
- **Data quality** — checks driven by `config/dataquality.yaml` and `app/utils/data_quality.py` (`app/routers/quality.py`).
- **Standardization** — `config/standardization.yaml`, `app/utils/data_standardization.py`.
- **Mapping** — `config/datamapping.yaml`, `app/utils/data_mapping.py`.
- **Transformation** — `config/transform.yaml`, `app/utils/data_transformation.py`.
- **Pipeline orchestration** — master catalog in `config/master.yaml`; run, preview, export via `app/routers/pipeline.py` and `ConfigLoader`.
- **EDA** — automated profiling/summary (`app/routers/eda.py`, `app/utils/eda_analysis.py`).
- **Web tools UI** — Jinja tool pages under `/tools` for the above flows.
- **Auth & tenancy basics** — session/cookie auth, user model, dashboard (`app/routers/auth.py`).
- **Job API (v1)** — `jobs`, `job_logs`, `job_artifacts` tables; `POST/GET /api/jobs`, logs and artifacts sub-routes; async execution via FastAPI `BackgroundTasks`; job types `pipeline` and `quality` (`app/routers/jobs.py`, `migrations/create_job_tables.py`).
- **Shared executors** — `pipeline_executor` and `quality_executor` used by both legacy routes and jobs.

### Pending

- **Unified “job” API (remaining)** — extend job types to EDA, ingestion, mapping, transformation; dedicated worker process; object storage for artifacts; correlate OpenLineage `run_id` with `job_id`.
- **Connectors** — S3/GCS, warehouses, SaaS sources (today **upload-centric**).
- **Streaming / incremental** — batch file model only.
- **Stronger idempotency & versioning** — re-runs, config versions, and rollback for pipeline definitions.
- **Non-coder “guided jobs”** — wizards and templates on top of existing APIs (no new engine required).

---

## Part 2 — Observability, catalog, and BI

### Done

- **Lineage tracking** — OpenLineage client and DataKru lineage tracker; Marquez-oriented URLs (`app/utils/datakru_lineage_tracker.py`, `app/routers/lineage.py`).
- **Lineage UI** — dashboard and tool templates.
- **Metabase integration** — auth/service routes and K8s-oriented setup (`app/routers/metabase_integration.py`, `METABASE_QUICK_REFERENCE.md`).
- **Dashboards API** — embed/list patterns (`app/routers/dashboards.py`).
- **Health** — health routes for ops.

### Pending

- **Asset search** — popularity, samples, and metadata search (Genie-style “find the right table/dataset”).
- **Run-linked lineage** — every pipeline/quality run emits consistent OpenLineage events.
- **Operational dashboards** — SLOs, failure rates, data freshness (beyond BI embeds).
- **Governance** — RBAC on datasets, audit trail for agent-initiated actions.

---

## Part 3 — Testing and data quality operations

### Done

- **Testing platform** — suites, tests, executions, results (`app/routers/testing.py`, `app/models/testing.py`, `app/services/test_executor.py`).
- **DB migrations** for testing tables (`migrations/create_testing_tables.py`).

### Pending

- **Schedule runner** — `TestSchedule` (cron/interval/once) is modeled; **execution loop not fully implemented** (API notes scheduling as future work).
- **Notifications** — Slack/email on failure (fields exist on schedules; wiring pending).
- **Agent-facing “expectations”** — map natural language to test definitions with human approval.

---

## Part 4 — Agent and voice (pre-SLM)

### Done

- **Voice microservice** — separate deployable; routes under `/voice-api` (ingress → `datakru-voice-service`).
- **Intents (rule-based)** — `help`, `run_quality`, `run_pipeline`, `lineage_lookup`, `eda_summary`, `dashboard_open` (`services/voice_service/voice_service/orchestrator.py`, `schemas.py`).
- **Confirm-before-side-effects** — quality, pipeline, EDA require confirmation; help/lineage/dashboard less restrictive (`docs/VOICE_TEST_MATRIX.md`).
- **Monolith client** — voice service calls main app with session cookie (`monolith_client.py`).
- **Dashboard Assistant UI** — transcript, send, record, confirm (`templates/auth/dashboard.html`, `static/js/voice_widget.js`).
- **Orchestrator unit tests** — auth, help, confirmation, missing entities (`services/voice_service/tests/test_orchestrator.py`).

### Pending

- **ASR in production** — `VOICE_ASR_ENABLED` defaults **false** in `k8s/base/voice-service.yaml`; mic path needs enable + CPU/RAM for Whisper.
- **ASR status in UI** — surface `/voice-api` status so users know if server-side transcription is available.
- **Optional transcribe-only step** — review/edit transcript before execute (today `/audio` transcribes and processes in one request).
- **`credentials: 'include'`** on fetches if voice base URL is ever cross-origin.
- **Broader tool coverage** — ingestion, standardization, mapping, transformation, testing not yet first-class voice intents.
- **No LLM/SLM in repo** — intent parsing is **keywords/heuristics**, not a language model.

---

## Part 5 — Speech stack (not the DE SLM)

### Done

- **Provider** — `faster-whisper` (Whisper weights), env-driven (`services/voice_service/voice_service/asr.py`).
- **Defaults** — `VOICE_ASR_MODEL=small`, CPU `int8`, language hints `en` / `hi` / `hinglish`.
- **Browser capture** — `MediaRecorder` → WebM → `POST /voice-api/audio`.

### Pending

- **Latency and cost** — model size tiers, GPU option, queue for long audio.
- **Client-side fallback** — Web Speech API where server ASR is off (optional).
- **Evaluation set** — Hindi/English/Hinglish regression clips (`VOICE_TEST_MATRIX.md` mentions `small` as a starting point).

**Clarification:** Whisper performs **acoustic encoding + text decoding** (subword text tokens inside the model). It is **not** the planned **data-engineering SLM** and does not replace tool routing.

---

## Part 6 — Platform, deploy, and automation

### Done

- **FastAPI monolith** — routers wired in `app/main.py`.
- **Docker prod image** — `Dockerfile.prod`, `.dockerignore` (e.g. `redesign/` excluded).
- **Kubernetes** — app, voice, MySQL, Marquez, Metabase bases and overlays; ingress for `/voice-api`.
- **Deploy workflow doc** — local → Git → image → cluster (`docs/DEPLOY_WORKFLOW.md`).
- **Blog, SEO, Decap CMS** — marketing and content pipeline.

### Pending

- **CI/CD in repo** — build/test/push/deploy (described in deploy doc, not necessarily wired as GitHub Actions).
- **Scheduled pipelines** — CronJob or in-app scheduler calling pipeline APIs.
- **Background workers** — long runs off the request thread (queue/worker pattern).
- **Secrets and env parity** — documented secrets; dev/prod feature flags (ASR, Marquez URLs).

---

## Part 7 — Future SLM (data engineering + MLOps)

**Not started in code.** This section is the **target** for model and product design.

### What the SLM should do

- **Route and plan** — map user goals to **validated tool schemas** (file paths, pipeline names, checks).
- **Clarify** — ask for missing slots; refuse unsafe or out-of-scope actions.
- **Explain** — summarize EDA, quality failures, lineage paths in plain language (Genie-style **monitor/diagnose**).
- **Propose diffs** — pipeline/config changes as **reviewable patches**, not silent writes (aligned with Genie “review diffs before apply”).
- **MLOps (later)** — propose training configs, evaluation metrics, registration, and deployment steps via **tools** (feature store, experiment tracking, model registry integrations TBD).

### What the SLM should not do

- Execute arbitrary code on raw production data without sandboxing and approval.
- Replace Unity Catalog–grade governance; DataKru should grow **audit + RBAC** first.

### Training direction (high level)

- **Base:** small open **instruction-tuned** model or API model with **fine-tune / adapters** on curated DE dialogs (tool calls, YAML snippets, error triage).
- **Data:** synthetic + redacted real traces (intent, tool args, outcomes); **no** customer PII in training by default.
- **Format:** JSON tool calls + chain-of-thought **internal** only; user sees summaries and confirmations.
- **Eval:** intent/slot accuracy, tool validity rate, regression on pipeline YAML, safety refusals.
- **Serving:** colocated **inference** for NLU/coach; heavy compute stays on existing DE and (future) training runtimes.

### Parallels to Genie Code + Lakeflow

| Genie / Lakeflow theme | DataKru equivalent (now → next) |
|------------------------|----------------------------------|
| Discover data via catalog + lineage | Lineage UI/API → **asset search + metadata** |
| Build/modify pipelines in NL | YAML + UI → **SLM proposes pipeline diffs** + confirm |
| Orchestrate jobs | Manual/K8s → **schedules + job API** |
| Debug failures in conversation | Logs scattered → **run history + SLM triage** on errors |
| DABs / CI/CD for data projects | Deploy docs → **CI + versioned configs** |
| MCP / custom skills | **Tool registry + MCP** for connectors and internal systems |

---

## Phased roadmap (summary)

1. **Harden deterministic layer** — job contract, connectors (priority sources), guided jobs for non-coders.
2. **Ops** — schedules, notifications, CI/CD, run history tied to lineage.
3. **Agent v1** — tool registry, specialist modules (ingestion, quality, connector, pipeline), confirm gates; expand voice intents.
4. **SLM v1** — structured tool calling over existing APIs; explanations and debug assist; eval harness.
5. **MLOps tools + SLM v2** — training/eval/register/deploy tools, experiment tracking integration, governance.

---

## Quick reference — models in use today

| Component | Technology | Notes |
|-----------|------------|--------|
| Speech-to-text | Sarvam `saaras:v3` (Whisper fallback) | Live when `SARVAM_API_KEY` set |
| Intent / planning | **sarvam-105b** tool calling (`BRAIN_PROVIDER=sarvam`) with rules fallback | Switch later via `openai_compat` — [DISHA_MULTIMODAL.md](DISHA_MULTIMODAL.md) |
| DE execution | Python + pandas, YAML configs, Jobs API | Deterministic; Disha 1.1 creates jobs |

---

## Related docs

- [DATA_AND_OPS_SPEC.md](DATA_AND_OPS_SPEC.md) — **master spec:** data, ops, ML, AI, MLOps, AIOps (current + future + sample flows)
- [DISHA_MULTIMODAL.md](DISHA_MULTIMODAL.md) — **vision follow-on** (photo → table → confirm → Jobs). Not in 1.1.
- [ML_OPENSOURCE_STACK.md](ML_OPENSOURCE_STACK.md) — OSS tool lists for MLOps & AIOps
- [DEPLOY_WORKFLOW.md](DEPLOY_WORKFLOW.md)
- [VOICE_TEST_MATRIX.md](VOICE_TEST_MATRIX.md)
- [k8s/README.md](../k8s/README.md)
- [METABASE_QUICK_REFERENCE.md](../METABASE_QUICK_REFERENCE.md)

*Last updated: 2026-10-23 — 1.1 agent work in progress; vision is documented only. Sarvam-105b is the live planner (this file’s “no LLM” line below is stale).*
