# DataKru — quick deploy (Hetzner k3s)

**Local ML first:** train and predict on your machine with [LOCAL_ML.md](LOCAL_ML.md) (`python scripts/local_ml_smoke.py`). Use this doc when you are ready for **K8s + MLflow service**.

Use this when you change the app (API, templates, jobs, migrations).  
**Repo root:** `dataengineeringapp/` (not parent `Code/`).

---

## A. On your Mac

```bash
cd /path/to/dataengineeringapp

# 1) Commit & push (so the image matches git)
# Canonical remote: https://github.com/DataKru/datakru.git — see docs/GIT_AND_GITHUB.md
git status
git push origin HEAD

# 2) App release version (human-friendly) + optional git SHA tag
# Bump deploy/RELEASE_VERSION (e.g. 1.01 → 1.02) when you ship to prod.
export REGISTRY=iamaditya010
export APP_VERSION=v$(cat deploy/RELEASE_VERSION | tr -d '[:space:]')
export TAG=${APP_VERSION}
export GIT_TAG=release-$(date +%Y%m%d)-$(git rev-parse --short HEAD)
echo "APP_VERSION=${APP_VERSION}  GIT_TAG=${GIT_TAG}"

# 3) Build & push (amd64 for Hetzner)
# Python/base image: see platform/toolchain.yaml (PYTHON_IMAGE / platform_bundle)
docker build --platform linux/amd64 -f Dockerfile.prod \
  --build-arg PYTHON_IMAGE=python:3.11-slim-bookworm \
  --build-arg PLATFORM_BUNDLE=2026.06.2 \
  -t ${REGISTRY}/datakru-app:${TAG} \
  -t ${REGISTRY}/datakru-app:${GIT_TAG} .
docker push ${REGISTRY}/datakru-app:${TAG}
docker push ${REGISTRY}/datakru-app:${GIT_TAG}
```

**Important:** On the server, roll out with **`GIT_TAG`** (e.g. `release-20260628-3685ebd`), not only `v1.03`. Reusing the same version tag without changing the Deployment image string often leaves the **old** image on the node (`imagePullPolicy: IfNotPresent`).

MLflow server image (when `docker/mlflow` or `k8s/base/mlflow.yaml` changes):

```bash
docker build --platform linux/amd64 -f docker/mlflow/Dockerfile \
  -t ${REGISTRY}/datakru-mlflow:v3.2.0 .
docker push ${REGISTRY}/datakru-mlflow:v3.2.0
```

Optional voice service (only if you changed it):

```bash
docker build --platform linux/amd64 -f services/voice_service/Dockerfile \
  -t ${REGISTRY}/datakru-voice-service:${TAG} .
docker push ${REGISTRY}/datakru-voice-service:${TAG}
```

---

## B. On the server (SSH)

`kubectl` from your laptop often **fails** (port **6443** blocked). Deploy from the node:

```bash
ssh root@95.217.134.72

export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
export TAG=release-20260628-3685ebd   # GIT_TAG from Mac build — must match git commit with your change

kubectl -n datakru-prod set image deployment/datakru-app \
  datakru-app=iamaditya010/datakru-app:${TAG}

kubectl -n datakru-prod rollout status deployment/datakru-app --timeout=300s

# Verify blog file is in the running pod (optional)
kubectl -n datakru-prod exec deploy/datakru-app -- ls -la /app/blogs/
```

Apply ML stack manifests (first time or after k8s ML changes):

```bash
kubectl apply -k k8s/overlays/prod
kubectl -n datakru-prod rollout status deployment/mlflow --timeout=300s
```

**Existing MySQL** (one-time): create MLflow database if the cluster predates the init script:

```bash
kubectl -n datakru-prod exec -it statefulset/mysql -- mysql -u root -p -e \
  "CREATE DATABASE IF NOT EXISTS mlflow; GRANT ALL ON mlflow.* TO 'dataeng_user'@'%'; FLUSH PRIVILEGES;"
```

Set default predict model after first train (edit one ConfigMap):

```bash
kubectl -n datakru-prod edit configmap ml-platform-config
# MLFLOW_PREDICT_MODEL_URI: "runs:/<run_id>/model" or models:/name/Production
kubectl -n datakru-prod rollout restart deployment/datakru-app
```

Voice (if rebuilt):

```bash
kubectl -n datakru-prod set image deployment/datakru-voice-service \
  datakru-voice-service=iamaditya010/datakru-voice-service:${TAG}
kubectl -n datakru-prod rollout status deployment/datakru-voice-service --timeout=300s
```

---

## C. Database migration (when needed)

Use the **same URL builder** as the app (password may contain `@`):

```bash
kubectl -n datakru-prod exec deploy/datakru-app -- /bin/sh -c \
  'export DATABASE_URL=$(python3 -c "import os, urllib.parse as u; h=os.environ.get(\"MYSQL_HOST\",\"mysql-service\"); p=os.environ.get(\"MYSQL_PORT\",\"3306\"); print(\"mysql+pymysql://\"+u.quote_plus(os.environ.get(\"MYSQL_USER\",\"\"))+\":\"+u.quote_plus(os.environ.get(\"MYSQL_PASSWORD\",\"\"))+\"@\"+h+\":\"+p+\"/\"+u.quote_plus(os.environ.get(\"MYSQL_DATABASE\",\"\")))") && python migrations/create_job_tables.py'
```

**Job tables only (first time):** if `create_job_tables.py` fails on MySQL FK, use:

```bash
kubectl -n datakru-prod exec deploy/datakru-app -- /bin/sh -c \
  'export DATABASE_URL=$(python3 -c "import os, urllib.parse as u; h=os.environ.get(\"MYSQL_HOST\",\"mysql-service\"); p=os.environ.get(\"MYSQL_PORT\",\"3306\"); print(\"mysql+pymysql://\"+u.quote_plus(os.environ.get(\"MYSQL_USER\",\"\"))+\":\"+u.quote_plus(os.environ.get(\"MYSQL_PASSWORD\",\"\"))+\"@\"+h+\":\"+p+\"/\"+u.quote_plus(os.environ.get(\"MYSQL_DATABASE\",\"\")))") && python migrations/run_job_tables_mysql.py'
```

(`run_job_tables_mysql.py` must exist in the image you deployed.)

---

## D. Smoke test

```bash
curl -fsS https://datakru.com/health
curl -fsS https://datakru.com/api/platform/version
```

Browser (logged in):

- https://datakru.com/
- https://datakru.com/tools/jobs — start **ml_train** on an uploaded CSV
- https://datakru.com/tools/ml — Train + Predict
- https://datakru.com/auth/dashboard

**ML smoke (cluster):**

```bash
kubectl -n datakru-prod exec deploy/datakru-app -- python -c \
  "import os; print('MLFLOW', os.environ.get('MLFLOW_TRACKING_URI'))"
kubectl -n datakru-prod get svc mlflow-service
```

**Public MLflow UI (`mlflow.datakru.com`):**

1. DNS: `A` record `mlflow` → same IP as `datakru.com` (Hetzner / Cloudflare).
2. Apply ingress (from repo on Mac, copy to server):

```bash
scp k8s/base/mlflow-ingress-standalone.yaml root@95.217.134.72:/root/
# on server:
kubectl apply -n datakru-prod -f /root/mlflow-ingress-standalone.yaml
```

Or merge into `ingress-observability.yaml` and `kubectl apply -f` that file.

3. Update ConfigMap + app env (browser links, not tracking):

```bash
kubectl -n datakru-prod patch configmap ml-platform-config --type merge -p '
{"data":{"MLFLOW_UI_URL":"https://mlflow.datakru.com","MLFLOW_UI_EXPERIMENTS_URL":"https://mlflow.datakru.com/#/experiments"}}'
kubectl -n datakru-prod set env deployment/datakru-app \
  MLFLOW_UI_URL=https://mlflow.datakru.com \
  MLFLOW_UI_EXPERIMENTS_URL='https://mlflow.datakru.com/#/experiments'
kubectl -n datakru-prod rollout status deployment/datakru-app --timeout=300s
```

4. Wait for cert-manager / `kubectl get certificate -n datakru-prod`, then open https://mlflow.datakru.com

Tracking from the app stays **internal**: `MLFLOW_TRACKING_URI=http://mlflow-service:5000`.

---

## E. Rollback

On the server:

```bash
kubectl -n datakru-prod rollout undo deployment/datakru-app
kubectl -n datakru-prod rollout status deployment/datakru-app
```

---

## F. Optional: kubectl from Mac (tunnel)

If you do **not** open 6443 on the firewall:

```bash
# Terminal 1 — keep open
ssh -N -L 6443:127.0.0.1:6443 root@95.217.134.72

# Point kubeconfig server to https://127.0.0.1:6443, then:
export KUBECONFIG=~/.kube/config-hetzner-datakru
kubectl -n datakru-prod get pods
```

---

## Checklist (copy per release)

- [ ] Bump [`platform/toolchain.yaml`](../platform/toolchain.yaml) if Python/packages/tools changed  
- [ ] Code committed & pushed  
- [ ] `docker build` + `docker push` app (`TAG`); MLflow image if needed  
- [ ] SSH → `set image` or `kubectl apply -k k8s/overlays/prod`  
- [ ] Migrations / MySQL `mlflow` DB (if any)  
- [ ] `/health` + `/api/platform/version` + `/tools/jobs` ML job  
- [ ] Note `TAG` in case you need rollback  

---

## Platform upgrade (single entry point)

See [platform/README.md](../platform/README.md): edit **toolchain.yaml** → requirements → rebuild images → verify version endpoint.

---

## More detail

- [DEPLOY_WORKFLOW.md](DEPLOY_WORKFLOW.md) — full workflow  
- [DEPLOY_RELEASE_CHECKLIST.md](DEPLOY_RELEASE_CHECKLIST.md) — jobs release notes  
- [k8s/TROUBLESHOOTING.md](../k8s/TROUBLESHOOTING.md) — Pending pods, image pull  
