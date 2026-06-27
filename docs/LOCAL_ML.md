# Local ML (v1) — train & predict before K8s

Use this on your Mac/Linux dev machine. **No Kubernetes or MLflow pod required** for v1: tracking uses a **local file store** under `./mlruns`.

K8s + `mlflow-service` comes later — see [DEPLOY_QUICK.md](DEPLOY_QUICK.md) when you are ready.

---

## 1. One-time setup

From repo root `dataengineeringapp/`:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Copy env template (optional; defaults work for local):

```bash
cp .env.example .env
```

---

## 2. Start the app

```bash
source .venv/bin/activate
python main.py
```

Open http://localhost:8000 — sign in, then:

| Page | What to do |
|------|------------|
| **Ingestion** | Upload a CSV with a label column (classification) |
| **Job runs** | Job type **ML train** → file path, target column, recipe |
| **ML Studio** | **Train** tab or **Predict** after you have a `model_uri` |

---

## 3. Local MLflow settings (default)

| Variable | Local default | Purpose |
|----------|---------------|---------|
| `MLFLOW_TRACKING_URI` | `file:./mlruns` | Experiment runs on disk |
| `MLFLOW_EXPERIMENT_NAME` | `datakru_tabular` | Experiment name |
| `MLFLOW_PREDICT_MODEL_URI` | *(empty until first train)* | Default for Predict API |

After a successful **ml_train** job, copy `model_uri` from Job run details (e.g. `runs:/abc123/model`) into `.env`:

```bash
MLFLOW_PREDICT_MODEL_URI=runs:/YOUR_RUN_ID/model
```

Restart `python main.py`, then use **ML Studio → Predict** without pasting the URI each time.

---

## 4. Automated smoke test (no browser)

```bash
source .venv/bin/activate
python scripts/local_ml_smoke.py
```

Runs: sample data → `ml_train` → predict with the returned `model_uri`. Exit code 0 = OK.

Unit/integration tests:

```bash
python tests/test_job_runner.py -v
python tests/test_jobs_integration.py -v
python tests/test_ml_predict.py -v
```

---

## 5. MLflow UI (separate app — not in DataKru menu)

DataKru **logs** to MLflow; the **experiment browser** is the official MLflow UI. It does not run inside `python main.py`.

**Terminal 1:** `python main.py`  
**Terminal 2:**

```bash
cd dataengineeringapp
bash scripts/run_mlflow_ui.sh
```

Open **http://127.0.0.1:5000** — you should see experiments/runs from `./mlruns`.

Optional (new trains go to the server directly):

```bash
# .env
MLFLOW_TRACKING_URI=http://127.0.0.1:5000
MLFLOW_UI_URL=http://127.0.0.1:5000
```

Restart the app. ML Studio shows an **Open tracking UI** link when `MLFLOW_UI_URL` is set.

---

## 6. Sample API flow (curl)

After login, use the session cookie from the browser or log in via API.

```bash
# Platform versions
curl -s http://localhost:8000/api/platform/version | python -m json.tool

# Recipes
curl -s -b "session_token=YOUR_TOKEN" http://localhost:8000/api/ml/recipes

# Start train job (sync for quick test)
curl -s -b "session_token=YOUR_TOKEN" -H "Content-Type: application/json" \
  -d '{"job_type":"ml_train","parameters":{"file_path":"tests/fixtures/ml_classify.csv","target_column":"label","recipe":"logistic_regression"},"run_async":false}' \
  http://localhost:8000/api/jobs
```

---

## 7. When moving to K8s

1. Build/push app image (see [platform/README.md](../platform/README.md)).
2. Build/push `datakru-mlflow` image, `kubectl apply -k k8s/overlays/prod`.
3. Create MySQL database `mlflow`, set `ml-platform-config` ConfigMap (`MLFLOW_TRACKING_URI=http://mlflow-service:5000`).
4. Re-run smoke on prod: `/api/platform/version`, one `ml_train` job, then Predict.

Local `./mlruns` data does **not** migrate automatically; re-train or export models from MLflow if needed.
