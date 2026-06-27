# DataKru — Data & Operations Specification

**Version:** 0.2 (draft)  
**Status:** Living document  
**Audience:** Product, engineering, and partners  
**Policy:** Core data and ML stack is **open source**; no Databricks/SageMaker/Personalize as platform engines.

**Related:** [DATA_AGENT_ROADMAP.md](DATA_AGENT_ROADMAP.md) · [ML_OPENSOURCE_STACK.md](ML_OPENSOURCE_STACK.md) · [DEPLOY_QUICK.md](DEPLOY_QUICK.md)

---

## 1. Purpose

This spec describes:

1. **What DataKru has today** for **data** (engineering, analytics prep) and **operations** (deploy, runs, observability).
2. **What is planned** for **ML**, **AI agents**, **MLOps**, and **AIOps**.
3. **Sample end-to-end flows** a user or operator can follow.

North star: a **data-engineering-first platform** where non-coders run governed pipelines and (future) ML experiments, while developers keep YAML, APIs, and OSS tools under the hood.

---

## 2. Terminology

| Term | Meaning on DataKru |
|------|---------------------|
| **Data (plane)** | Ingestion, quality, transform, pipeline, EDA, lineage, BI hooks |
| **Ops (plane)** | Jobs, deploy, K8s, health, logs at product level, future Prometheus/Grafana |
| **MLOps** | Train, track, register, serve, monitor **models** and **ml data** (MLflow, sklearn, Evidently, …) |
| **AIOps** | Monitor and alert on **platform** health (pods, APIs, queues, infra) |
| **AI (agent)** | Assistant, voice, future SLM for tool routing and coaching — not the training engine |
| **Deterministic layer** | pandas + YAML + FastAPI; all mutations and metrics from code |

---

## 3. Current state — Data plane

### 3.1 Capabilities (shipped)

| Capability | User entry | API / backend | Config / storage |
|------------|------------|---------------|------------------|
| **Ingestion** | `/tools/ingestion` | `/api/ingestion/*` | `uploads/user_{id}/` |
| **EDA** | `/tools/eda` | `/api/eda/*` | Reports under user paths |
| **Quality** | `/tools/quality` | `/api/quality/*` | `config/dataquality.yaml` |
| **Standardization** | `/tools/standardization` | `/api/standardization/*` | `config/standardization.yaml` |
| **Mapping** | `/tools/mapping` | `/api/mapping/*` | `config/datamapping.yaml` |
| **Transformation** | `/tools/transformation` | `/api/transformation/*` | `config/transform.yaml` |
| **Pipeline** | `/tools/pipeline` | `/api/pipeline/*` | `config/master.yaml` |
| **Lineage** | `/tools/lineage`, lineage dashboard | `/api/lineage/*` | OpenLineage + Marquez |
| **Testing** | `/tools/testing` | `/api/testing/*` | MySQL test tables |
| **Job runs** | `/tools/jobs` | `/api/jobs` | MySQL `jobs`, `job_logs`, `job_artifacts` |
| **ML Studio** | `/tools/ml` | `/api/ml/*`, jobs | MLflow tracking; predict v1 |
| **BI** | Metabase redirect / embed | `/api/dashboards/*`, Metabase integration | External Metabase |

**Job types (today):** `pipeline`, `quality`, `ml_split`, `ml_train`, `ml_experiment` — async via FastAPI background tasks; artifacts on disk (JSON, CSV, MLflow URIs).

**Auth:** Session cookie; per-user upload and job isolation.

### 3.2 Data plane — gaps (known)

- Upload-centric; no first-class **S3/GCS/warehouse connectors**.
- Batch files only; no streaming.
- Not all steps exposed as **job types** (EDA, mapping, etc. still mostly sync tool APIs).
- **Asset catalog / search** beyond lineage browse.
- Pipeline/config **versioning and rollback** is manual.

---

## 4. Current state — Operations plane

### 4.1 Capabilities (shipped)

| Area | What exists |
|------|-------------|
| **Runtime** | FastAPI monolith + optional **voice microservice** on **k3s** (Hetzner) |
| **Data store** | MySQL (app, jobs, tests, users) |
| **Deploy** | Docker Hub image, `kubectl set image`, [DEPLOY_QUICK.md](DEPLOY_QUICK.md) |
| **Health** | `/health` |
| **Product run logs** | Job logs in DB; pipeline JSON under `static/reports/`, outputs under `output/` |
| **Ingress** | App, voice `/voice-api`, observability hosts (Marquez, Metabase) per k8s overlays |
| **Secrets** | K8s secrets (`mysql-secret`, `app-secret`); DB URL via env |

### 4.2 Operations — gaps (known)

- No in-repo **CI/CD** (GitHub Actions) wired by default.
- **Scheduled** pipelines / test schedules not fully executed.
- No dedicated **worker queue** for long jobs (runs in app process).
- **AIOps stack** (Prometheus, Grafana, Loki, alerting) not deployed as standard yet.
- **6443** often blocked; deploy via **SSH on node** documented.

---

## 5. Current state — ML & AI

### 5.1 ML (tabular training)

| Item | Status |
|------|--------|
| Train/test split, model training UI | **Shipped** via Jobs + `/tools/ml` |
| MLflow / experiment registry | **k8s** `mlflow-service` + MySQL backend (see k8s/base/mlflow.yaml) |
| `/tools/ml` | **Shipped** — Train + Predict v1 |

ML prep **is** available via existing EDA, quality, and pipeline jobs.

### 5.2 AI (agent & voice)

| Item | Status |
|------|--------|
| Dashboard **Assistant** (text) | Shipped |
| **Voice** microservice + intents (quality, pipeline, EDA, lineage, dashboards) | Shipped (rule-based) |
| **faster-whisper** ASR | Implemented; **off** in prod by default |
| **SLM / LLM** for intent or planning | **Not in repo** |
| Voice → **Jobs API** | **Not wired** (calls legacy sync APIs) |

---

## 6. Future state — Data plane

| Priority | Feature | Outcome |
|----------|---------|---------|
| P0 | Extend **Jobs API** (`eda`, `ml_split`, `ml_train`, `ml_experiment`) | One run ID for full prep + ML |
| P0 | **`/tools/ml`** wizard | Non-coder: select data → optional EDA/quality → split → train |
| P1 | **Connectors** (S3, GCS, Postgres read-only) | Beyond upload |
| P1 | Job ↔ **OpenLineage** correlation (`job_id`, `mlflow.run_id`) | End-to-end trace |
| P2 | Config **versioning** + guided templates | Safer repeatability |
| P2 | **Asset search** (metadata, samples) | Discover datasets |
| P3 | Streaming / incremental | Optional; larger scope |

**OSS alignment:** pandas, ydata-profiling, OpenLineage, Marquez, optional DVC/Feast later.

---

## 7. Future state — MLOps (open source)

Target: **OSS-only** lifecycle on the same cluster as the app.

| Phase | Scope | Primary OSS |
|-------|--------|-------------|
| **M1** | Train/test split + sklearn templates; log to **MLflow** | MLflow, scikit-learn, Jobs API |
| **M2** | Multi-model leaderboard; optional LightGBM/XGBoost | + Optuna (tuning) |
| **M3** | Register + **predict v1** (MLflow pyfunc in FastAPI) | KServe when scale needed |
| **M4** | Drift / quality on holdout or production sample | Evidently, whylogs |
| **M5** | Multi-step ML DAGs | Flyte or Metaflow (optional) |
| **M6** | K8s-scale serving | KServe or Seldon |

**Developer control:** YAML/JSON **recipes** (algorithm, hyperparams, limits); optional custom Python in sandboxed worker (later).

**Explicit non-goals (core):** Databricks ML, SageMaker training, Amazon Personalize as engine.

---

## 8. Future state — AIOps (open source)

Target: observe **platform** that runs data + ML workloads.

| Phase | Scope | Primary OSS |
|-------|--------|-------------|
| **A1** | Metrics + dashboards for nodes and app | Prometheus, Grafana |
| **A2** | Centralized pod logs | Loki, Promtail |
| **A3** | Alerts (restart loops, OOM, job failure rate) | Alertmanager |
| **A4** | Tracing for FastAPI and job spans | OpenTelemetry, Tempo/Jaeger |
| **A5** | Autoscale job workers | Keda (optional) |

**Overlap with MLOps:** training/inference latency and error rates appear in Grafana; **model drift** stays in Evidently/MLflow, not in infra metrics alone.

---

## 9. Future state — AI (agent & SLM)

| Phase | Scope |
|-------|--------|
| **AI1** | Tool registry: all job types + ML recipes callable with confirm |
| **AI2** | **SLM** via OSS runtime (**Ollama** first, **vLLM** if scale) — intent, slots, summaries; not execution | *Deferred — not deployed in current phase* |
| **AI3** | Specialist modules (ingestion, quality, ML coach) behind one coordinator |
| **AI4** | Voice ASR on in prod; voice creates **Jobs** and polls status |
| **AI5** | MCP / skills for external systems (optional) |

**Principle:** SLM proposes **validated tool calls**; deterministic code runs mutations.

---

## 10. Sample workflows

### 10.1 Data only (today — analyst)

1. Log in → **Ingestion** → upload CSV.  
2. **EDA** → profile report.  
3. **Job runs** → **Full pipeline** on `uploads/user_N/file.csv`.  
4. Download artifacts from run details (results JSON + output CSV).  
5. Optional: **Lineage** lookup; **Metabase** for charts.

### 10.2 Data + quality gate (today — governed path)

1. Upload → **Quality** job (or pipeline with quality step).  
2. Review quality JSON artifact.  
3. If pass → pipeline or export.  
4. Optional: **Testing** suite on same file (sync API).

### 10.3 ML experiment (future — citizen data scientist)

1. **`/tools/ml`** → select dataset + **target column**.  
2. Optional: run **EDA** snapshot (job child or cached report).  
3. Optional: **quality** job.  
4. **Train/test split** (stratified, seed, ratios).  
5. Pick templates: e.g. Logistic Regression + Random Forest.  
6. **Run experiment** → Jobs API `ml_experiment` → logs + **MLflow** runs.  
7. Compare metrics in UI; link to MLflow for developers.  
8. Register winner → future **predict** endpoint.

### 10.4 Developer path (future)

1. Same as 10.3 via **POST /api/jobs** with JSON recipe.  
2. Edit recipe in Git; CI runs integration tests.  
3. MLflow UI for params/artifacts; Flyte DAG for heavy multi-step.  
4. Deploy model via BentoML/KServe manifest in k8s.

### 10.5 Operator path (future — AIOps)

1. Grafana dashboard: app CPU, job duration p95, MLflow up/down.  
2. Alert: `datakru-app` restart loop or job failure spike.  
3. SSH/kubectl on node; Loki query by `job_id`.  
4. Rollback image per [DEPLOY_QUICK.md](DEPLOY_QUICK.md).

### 10.6 Agent path (future — AI + data + ML)

1. User: “Run quality on my latest upload, then train a classifier on column `churn`.”  
2. SLM → tool plan: `ingestion/recent-files` → `jobs quality` → `jobs ml_experiment`.  
3. User confirms side effects.  
4. Assistant returns plain-language summary + links to Job runs and MLflow.

---

## 11. Reference architecture (target)

```text
┌─────────────────────────────────────────────────────────────────┐
│  Experience                                                     │
│  /tools/*  ·  /auth/dashboard (Assistant)  ·  /tools/ml (future)│
└────────────────────────────┬────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────┐
│  Control plane                                                  │
│  FastAPI  ·  Jobs API  ·  Auth  ·  (future) SLM router          │
└────────────────────────────┬────────────────────────────────────┘
                             │
         ┌───────────────────┼───────────────────┐
         ▼                   ▼                   ▼
┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
│ Data executors  │ │ ML executors    │ │ Voice service   │
│ pipeline,       │ │ sklearn,        │ │ Whisper ASR,    │
│ quality, EDA…   │ │ MLflow client   │ │ rule/SLM intent │
└────────┬────────┘ └────────┬────────┘ └────────┬────────┘
         │                   │                   │
         └───────────────────┼───────────────────┘
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│  Storage                                                        │
│  MySQL  ·  PVC (uploads/output)  ·  MLflow backend store        │
└────────────────────────────┬────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────┐
│  Observability & ops (future AIOps + partial today)               │
│  Marquez/Metabase  ·  Prometheus/Grafana/Loki  ·  /health         │
└─────────────────────────────────────────────────────────────────┘
```

---

## 12. OSS tool map (summary)

| Concern | Today | Future (OSS) |
|---------|--------|----------------|
| DE execution | pandas, YAML | Same + connectors |
| Runs | Jobs API, MySQL logs | + worker queue, Flyte optional |
| Lineage | OpenLineage, Marquez | + job/ml run IDs |
| BI | Metabase | Same |
| ML tracking | — | **MLflow** |
| ML train | — | **sklearn**, LightGBM, Optuna |
| ML monitor | — | **Evidently**, whylogs |
| ML serve | — | BentoML, KServe |
| Platform monitor | health, k8s probes | **Prometheus**, **Grafana**, **Loki** |
| Agent inference | rules (no LLM) | **Ollama** → **vLLM** + MLflow eval logs *(later)* |

Full lists: [ML_OPENSOURCE_STACK.md](ML_OPENSOURCE_STACK.md).

---

## 13. Phased roadmap (cross-cutting)

| Phase | Data | MLOps | AIOps | AI |
|-------|------|-------|-------|-----|
| **Now** | Jobs: pipeline, quality, **ml_***; `/tools/ml` | MLflow on k3s, sklearn jobs | Deploy docs, health | Assistant + voice (rules) |
| **Next** | Job types for EDA; connectors design | MLflow on k8s, `/tools/ml`, `ml_train` | Prometheus + Grafana lite | ASR on; voice → jobs |
| **Then** | Asset search, schedules | Experiments, registry, predict v1 | Loki + alerts | SLM tool calling |
| **Later** | Streaming, Feast/DVC | Flyte, KServe, drift jobs | OTel, Keda | Specialist agents, MCP |

Detail per area: [DATA_AGENT_ROADMAP.md](DATA_AGENT_ROADMAP.md).

---

## 14. Non-goals (current spec)

- Proprietary ML platforms as **core** (Databricks, SageMaker, Personalize).
- Arbitrary user Python on shared workers without sandbox (until designed).
- Replacing deterministic DE with an LLM executing pandas.
- Enterprise catalog parity (Unity Catalog) in v1.

---

## 15. Success criteria (examples)

| Persona | “Done” looks like |
|---------|-------------------|
| **Analyst** | Upload → job → download clean file + report without CLI |
| **ML beginner** | One wizard → comparable models + clear winner metric |
| **Developer** | Recipe in Git + MLflow run + same API as UI |
| **Operator** | Dashboard + alert before users notice outage |
| **Agent user** | Natural language → confirmed jobs → status in one thread |

---

## 16. Document history

| Version | Date | Notes |
|---------|------|--------|
| 0.1 | 2026-05-13 | Initial roadmap split |
| 0.2 | 2026-05-16 | Data & ops spec: current/future, samples, MLOps/AIOps |

*Update this spec when job types, MLflow, or observability stack lands in production.*
