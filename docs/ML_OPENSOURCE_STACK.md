# Open-source AIOps & MLOps stack (DataKru)

**Policy:** ML and operations tooling is **open source only** in the core platform — no Databricks, SageMaker, or Personalize as the engine.

**Two layers:**

| Layer | What it is | Question it answers |
|--------|------------|---------------------|
| **MLOps** | Machine learning **lifecycle** | How do we train, register, deploy, and monitor **models** and **data**? |
| **AIOps** | **IT / platform** operations (often ML-assisted) | How do we keep **apps, K8s, jobs, and APIs** healthy, observable, and alertable? |

Both belong on DataKru: **MLOps** powers `/tools/ml` and experiments; **AIOps** keeps `datakru-app`, jobs, MLflow, and inference pods running on Hetzner k3s.

---

## Locked decisions (product)

| Area | Now / v1 | Future (keep on radar) |
|------|-----------|-------------------------|
| **Experiment hub** | **[MLflow](https://mlflow.org/)** | **[ClearML](https://github.com/clearml/clearml)** — optional second hub if remote agents / fleet orchestration is needed |
| **Orchestration** | **DataKru Jobs API** | **[Dagster](https://docs.dagster.io/)** default for scheduled DE + ML; **[Airflow](https://airflow.apache.org/)** if team needs it |
| **Feature store** | — (prep via DE + Jobs) | **Feast** + **DVC** for versioned datasets |
| **Product APIs** | **FastAPI** (monolith) | Same |
| **Inference v1** | **MLflow pyfunc** in FastAPI (`POST /api/ml/predict`) | **KServe** on k3s when you need scale / canary |
| **UI** | [`/tools/ml`](/tools/ml) Predict + Train; [`/tools/jobs`](/tools/jobs) ML job types | Leaderboard polish |
| **Platform upgrades** | [`platform/toolchain.yaml`](../platform/toolchain.yaml) + `GET /api/platform/version` | Lockfile optional |
| **LLM / SLM runtime** | **Not needed** — assistant uses rules; Whisper for ASR only | **[Ollama](https://ollama.com/)** or **[vLLM](https://github.com/vllm-project/vllm)** when **SLM v1** (agent NLU/coach) ships — see below |

Training stack through feature-store phase: **sklearn**, **LightGBM/XGBoost**, **Optuna** as needed — unchanged from tables below.

### MLflow predict (v1 — in FastAPI)

| Env | Purpose |
|-----|---------|
| `MLFLOW_TRACKING_URI` | MLflow server or local `file:./mlruns` |
| `MLFLOW_PREDICT_MODEL_URI` | Default model, e.g. `models:/my_classifier/Production` or `runs:/<id>/model` |
| `MLFLOW_MODELS_DIR` | Optional; root for allowed `file:` URIs (default: `./models`) |

**API:** `GET /api/ml/status` · `POST /api/ml/predict` with `{ "instances": [{...}], "model_uri": "..." }` (uri optional if default set).  
**UI:** `/tools/ml` → Predict panel.

---

## MLOps — open-source tools (by lifecycle stage)

### Experiment tracking & model registry

**Now:** **MLflow** for experiments, params, metrics, artifacts, and Model Registry.  
**Future:** **ClearML** stays on the roadmap as an **optional** platform — not discarded; adopt if MLflow + Jobs + KServe is not enough.

| Tool | License | Role |
|------|---------|------|
| **[MLflow](https://mlflow.org/)** | Apache 2.0 | **Primary (v1):** experiments, registry, pyfunc; agent eval logs later |
| **[ClearML](https://github.com/clearml/clearml)** | Apache 2.0 | **Future optional:** remote agents, unified pipeline UI |
| **[DVC](https://dvc.org/)** | Apache 2.0 | **Later:** dataset versioning with Git + object storage |

Skip if OSS-only strict on *SaaS*: W&B, Neptune (not open core).

#### MLflow vs ClearML (reference)

| | **MLflow** | **ClearML** |
|---|------------|-------------|
| **DataKru v1** | Jobs run sklearn → `mlflow.log_*` | Defer |
| **When to add ClearML** | — | GPU agent fleet or org standard on ClearML |

### Data prep (reuse DataKru DE)

| Tool | License | Role |
|------|---------|------|
| **pandas / ydata-profiling** | BSD / MIT | EDA (already in app) |
| **DataKru quality + pipeline** | — | Cleanup before train |
| **DataKru Jobs API** | — | Async `ml_split`, `ml_train`, `ml_experiment` |

### Training (tabular v1)

| Tool | License | Role |
|------|---------|------|
| **[scikit-learn](https://scikit-learn.org/)** | BSD | Baselines, splits, metrics |
| **[LightGBM](https://lightgbm.readthedocs.io/)** | MIT | Boosting on CPU |
| **[XGBoost](https://xgboost.readthedocs.io/)** | Apache 2.0 | Boosting |
| **[CatBoost](https://catboost.ai/)** | Apache 2.0 | Categorical features |
| **[Optuna](https://optuna.org/)** | MIT | Hyperparameter tuning |

### Workflow orchestration (multi-step ML)

| Tool | License | Role |
|------|---------|------|
| **DataKru Jobs** | — | **v1** orchestration inside the app |
| **[Dagster](https://docs.dagster.io/)** | Apache 2.0 | **Default** for scheduled DE + ML (asset-oriented) |
| **[Airflow](https://airflow.apache.org/)** | Apache 2.0 | **If needed** — use when ops already standard on Airflow |
| **[Flyte](https://flyte.org/)** / **[Metaflow](https://metaflow.org/)** | Apache 2.0 | Optional for heavy K8s ML DAGs |
| **[Prefect](https://docs.prefect.io/)** | Apache 2.0 | Lighter scheduler; lower priority |

Jobs + sklearn + MLflow through **Feast** is enough without Kubeflow unless multi-hour GPU DAGs appear.

### Feature store & data versioning (later)

| Tool | License | Role |
|------|---------|------|
| **[Feast](https://feast.dev/)** | Apache 2.0 | **Planned** online/offline features |
| **[DVC](https://dvc.org/)** | Apache 2.0 | Versioned datasets |
| **Delta Lake / Iceberg** | Apache 2.0 | Table formats (usually needs Spark) |

### Model serving (inference)

| Tool | License | Role |
|------|---------|------|
| **FastAPI** (DataKru) | — | **Product APIs**; **v1 predict:** `POST /api/ml/predict` loads **MLflow pyfunc** |
| **[KServe](https://kserve.github.io/)** | Apache 2.0 | **Primary production inference** on k3s |
| **MLflow Models (pyfunc)** | Apache 2.0 | Packaging for KServe or sidecar |
| **[BentoML](https://docs.bentoml.com/)** | Apache 2.0 | Optional simpler service layer |
| **[Seldon Core](https://docs.seldon.io/)** | Apache 2.0 | Only if already on Seldon |
| **[ONNX Runtime](https://onnxruntime.ai/)** | MIT | Runtime inside serving image |

**Split:** FastAPI = auth, jobs, UI, integrations. KServe = model pods, scale, canary — not every model in the monolith long term.

### Model & data monitoring (MLOps — “after deploy”)

| Tool | License | Role |
|------|---------|------|
| **[Evidently](https://github.com/evidentlyai/evidently)** | Apache 2.0 | Drift & quality reports |
| **[whylogs](https://github.com/whylabs/whylogs)** | Apache 2.0 | Data profiles over time |
| **[NannyML](https://github.com/NannyML/nannyml)** | Apache 2.0 | Performance without fresh labels |
| **[Alibi Detect](https://github.com/SeldonIO/alibi-detect)** | Apache 2.0 | Outlier / drift detection |
| **[OpenLineage + Marquez](https://marquezproject.ai/)** | Apache 2.0 | **Already on DataKru:** lineage from data → job → model artifact |

### Explainability

| Tool | License | Role |
|------|---------|------|
| **[SHAP](https://github.com/shap/shap)** | MIT | Global/local importance |
| **[InterpretML](https://interpret.ml/)** | MIT | Interpretable models + dashboards |

### LLM / agent track (later — not in scope now)

**Decision:** **Do not deploy Ollama, vLLM, LangChain, or an in-app LLM for the current phase.** Tabular MLOps (MLflow, sklearn, Predict v1) and deterministic DE do not depend on them.

When you reach **SLM / agent v1** ([DATA_AGENT_ROADMAP.md](DATA_AGENT_ROADMAP.md) Phase 4+), you need an **OSS place to run a text model** for intent, slot filling, summaries, and tool-call proposals — execution stays in FastAPI jobs and YAML.

| Tool | License | When to use |
|------|---------|-------------|
| **[MLflow](https://mlflow.org/)** | Apache 2.0 | **With agents (later):** log prompts, params, eval metrics — same hub as tabular ML |
| **[Ollama](https://ollama.com/)** | MIT | **Later, first step:** local/single-node inference (dev, Hetzner CPU, small models) |
| **[vLLM](https://github.com/vllm-project/vllm)** | Apache 2.0 | **Later, scale:** GPU, many concurrent agent requests on k3s |
| **LangChain / LlamaIndex** | MIT | Optional glue for RAG/tool chains — only if you outgrow a thin custom router |

#### Ollama vs vLLM (reference)

| | **Ollama** | **vLLM** |
|---|------------|----------|
| **Purpose** | Easy OSS LLM server (pull & run models) | Production LLM serving (throughput, batching) |
| **Typical hardware** | CPU or 1 GPU, one box | GPU cluster / K8s |
| **DataKru timing** | Pilot SLM beside app or on dev laptop | Production assistant load |

**Not for:** sklearn training, MLflow pyfunc predict, pipeline/quality jobs, or Whisper speech-to-text (that remains **faster-whisper**).

**Related today:** Dashboard Assistant + voice **orchestrator (rules)** — no LLM endpoint required.

---

## AIOps — open-source tools (platform & app operations)

AIOps here means: **observe, alert, and troubleshoot** the DataKru platform (K8s, FastAPI, MySQL, job workers, MLflow, future inference services) — not training models.

### Metrics & dashboards

| Tool | License | Role |
|------|---------|------|
| **[Prometheus](https://prometheus.io/)** | Apache 2.0 | Scrape metrics (pods, nodes, custom app metrics) |
| **[Grafana](https://grafana.com/oss/)** | AGPL 3.0 | Dashboards: CPU, memory, request rate, job duration |
| **[kube-state-metrics](https://github.com/kubernetes/kube-state-metrics)** | Apache 2.0 | K8s object metrics |
| **[node-exporter](https://github.com/prometheus/node_exporter)** | Apache 2.0 | Node CPU/RAM/disk |

You already expose **Marquez / Metabase** for data lineage and BI; they are not a substitute for **Prometheus + Grafana** for SRE-style alerts.

### Logs & traces

| Tool | License | Role |
|------|---------|------|
| **[Loki](https://grafana.com/oss/loki/)** | AGPL 3.0 | Log aggregation (pairs with Grafana) |
| **[Promtail](https://grafana.com/docs/loki/latest/clients/promtail/)** | AGPL 3.0 | Ship pod logs to Loki |
| **[OpenTelemetry](https://opentelemetry.io/)** | Apache 2.0 | Traces/metrics/logs instrumentation in FastAPI |
| **[Jaeger](https://www.jaegertracing.io/)** or **[Tempo](https://grafana.com/oss/tempo/)** | Apache 2.0 / AGPL | Distributed tracing |

DataKru **job_logs** in MySQL are **product-level** run logs; **Loki** is for **platform** debugging.

### Alerting & incident response

| Tool | License | Role |
|------|---------|------|
| **[Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/)** | Apache 2.0 | Routes Prometheus alerts (Slack, email, PagerDuty webhook) |
| **[Grafana Alerting](https://grafana.com/docs/grafana/latest/alerting/)** | AGPL 3.0 | Unified alert rules on metrics/logs |
| **[Keep](https://github.com/keephq/keep)** | Apache 2.0 | OSS alert correlation / workflow (AIOps-style) |

### K8s health & reliability

| Tool | License | Role |
|------|---------|------|
| **Kubernetes liveness/readiness** | — | Already on deployments |
| **[cert-manager](https://cert-manager.io/)** | Apache 2.0 | TLS (you use on ingress) |
| **[Goldilocks](https://github.com/FairwindsOps/goldilocks)** | Apache 2.0 | Right-size CPU/memory requests |
| **[Keda](https://keda.sh/)** | Apache 2.0 | Scale workers on queue depth (future job worker) |

### ML-specific AIOps overlap (watch serving + training jobs)

| Signal | Tool | Layer |
|--------|------|--------|
| Training job failed / slow | Prometheus + Grafana + DataKru Jobs status | AIOps + product |
| Inference latency / 5xx | Prometheus on BentoML/KServe | AIOps |
| Model drift | Evidently / whylogs scheduled jobs | MLOps |
| Data pipeline broke | OpenLineage + alerts on failed runs | MLOps + DE |

---

## How AIOps and MLOps fit together on DataKru

```text
                    ┌─────────────────────────────────────┐
                    │  AIOps (platform)                    │
                    │  Prometheus · Grafana · Loki · OTel  │
                    │  Alertmanager · K8s probes           │
                    └─────────────────┬───────────────────┘
                                      │ watches
┌──────────────┐    Jobs API    ┌─────▼─────┐    MLflow    ┌──────────────┐
│ User /tools/ml│ ─────────────►│ datakru-app│────────────►│ experiments  │
│ DE + EDA     │               │ + workers  │              │ + registry   │
└──────────────┘                └─────┬─────┘              └──────────────┘
                                      │
                              MLOps: sklearn train
                              Evidently drift jobs
                              KServe inference (FastAPI = product APIs)
```

---

## Suggested phased adoption (OSS only)

| Phase | MLOps | AIOps |
|-------|--------|--------|
| **Now** | Jobs + sklearn + **MLflow** tracking | K8s probes + **Grafana Cloud free** or self-host Prometheus/Grafana lite |
| **Next** | `/tools/ml` wizard, `ml_train` job type | **Loki** for app logs; alerts on pod restarts / OOM |
| **Later** | Dagster schedules, **KServe**, Evidently, Feast | **OpenTelemetry** in FastAPI; SLO dashboards for `/api/jobs` |

---

## What we do not use in core

- Databricks, SageMaker, Personalize as engines  
- Proprietary-only MLOps (W&B, Neptune) unless policy changes  
- Closed AIOps suites (Datadog, New Relic, Dynatrace) as **required** stack — optional external if you already pay for them  

---

## DataKru already in place (maps to both)

| Existing | MLOps | AIOps |
|----------|--------|--------|
| Jobs API + UI | Train/eval runs | Job failure visibility (extend with metrics) |
| EDA / quality / pipeline | ML prep | — |
| OpenLineage / Marquez | Lineage | — |
| Marquez / Metabase ingress | — | Partial observability UI |
| k8s README / troubleshooting | — | Runbook-style ops |

---

## Next implementation steps

1. **MLOps v1:** MLflow on k8s + sklearn + Jobs + replace `/tools/ml` coming-soon with wizard  
2. **AIOps v1:** Prometheus + Grafana on the Hetzner node (or kube-prometheus-stack)  
3. **Inference v1 (shipped in app):** MLflow pyfunc via **`POST /api/ml/predict`** — env `MLFLOW_TRACKING_URI`, `MLFLOW_PREDICT_MODEL_URI`; then **KServe** for prod scale  
4. **Orchestration:** **Dagster** when Jobs + cron are not enough; Airflow optional  

Update [DATA_AGENT_ROADMAP.md](DATA_AGENT_ROADMAP.md) and [DATA_AND_OPS_SPEC.md](DATA_AND_OPS_SPEC.md) when phases ship.
