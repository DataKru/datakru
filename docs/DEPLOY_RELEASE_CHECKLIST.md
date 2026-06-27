# Release checklist (Docker → Kubernetes)

Use this after you change app code (API, templates, jobs UI, migrations). Your Docker build/push to **Docker Hub** (`iamaditya010/datakru-app:<tag>`) is correct; the cluster still needs an explicit rollout and DB steps.

## Prerequisites

- Git repo: `dataengineeringapp/` (not parent `Code/`)
- `export KUBECONFIG=~/.kube/config-hetzner-datakru` (or your prod kubeconfig)
- Namespace: **`datakru-prod`** (adjust if yours differs)

## 1. Commit and tag the image

```bash
cd /path/to/dataengineeringapp
git status   # commit/push before prod if you use CI or multiple builders

export REGISTRY=iamaditya010
export TAG=jobs-$(date +%Y%m%d)-$(git rev-parse --short HEAD)
echo "TAG=$TAG"
```

## 2. Build and push (Apple Silicon → amd64 nodes)

```bash
docker build --platform linux/amd64 -f Dockerfile.prod -t ${REGISTRY}/datakru-app:${TAG} .
docker push ${REGISTRY}/datakru-app:${TAG}
```

## 3. Roll out on Kubernetes (this is still “direct” deploy — by image tag)

```bash
kubectl -n datakru-prod set image deployment/datakru-app \
  datakru-app=${REGISTRY}/datakru-app:${TAG}

kubectl -n datakru-prod rollout status deployment/datakru-app --timeout=300s
```

Optional: update `k8s/overlays/prod/kustomization.yaml` `newTag` and `kubectl apply -k k8s/overlays/prod` so Git matches cluster.

**You are not blocked from deploying.** You deploy by **changing the image tag** on the Deployment, not by SSH-ing to the server and running `docker run`.

## 4. Confirm the pod is Running (required before `exec`)

```bash
kubectl -n datakru-prod get pods -l app=datakru-app
kubectl -n datakru-prod describe pod -l app=datakru-app | tail -30
```

If **STATUS is Pending** and you see **“pod does not have a host assigned”** when using `kubectl exec`:

- The scheduler has not placed the pod on a node yet (CPU/memory, PVC, or node issue).
- Fix scheduling first (see `k8s/TROUBLESHOOTING.md` → Pods stuck in Pending).
- Do **not** run migrations until at least one pod is **Running**.

## 5. Job tables migration (once per environment)

Only when `datakru-app` pod is **Running** and the new image includes `migrations/create_job_tables.py`:

```bash
# Use the same URL builder as the running app (fixes passwords with @ in them)
kubectl -n datakru-prod exec deploy/datakru-app -- /bin/sh -c \
  'export DATABASE_URL=$(python3 -c "import os, urllib.parse as u; h=os.environ.get(\"MYSQL_HOST\",\"mysql-service\"); p=os.environ.get(\"MYSQL_PORT\",\"3306\"); print(\"mysql+pymysql://\"+u.quote_plus(os.environ.get(\"MYSQL_USER\",\"\"))+\":\"+u.quote_plus(os.environ.get(\"MYSQL_PASSWORD\",\"\"))+\"@\"+h+\":\"+p+\"/\"+u.quote_plus(os.environ.get(\"MYSQL_DATABASE\",\"\")))") && python migrations/create_job_tables.py'
```

If `exec` still fails, use a one-off Job (same image + env as the app):

```bash
kubectl -n datakru-prod run job-migrate-$(date +%s) \
  --rm -it --restart=Never \
  --image=${REGISTRY}/datakru-app:${TAG} \
  --env-from=deployment/datakru-app \
  -- python migrations/create_job_tables.py
```

(Adjust if your deployment name/env differ.)

## 6. Smoke tests

```bash
curl -fsS https://datakru.com/health
```

In browser (logged in):

- https://datakru.com/tools/jobs — list runs, start quality/pipeline job
- https://datakru.com/auth/dashboard — Assistant still works

## 7. Rollback

```bash
kubectl -n datakru-prod rollout undo deployment/datakru-app
kubectl -n datakru-prod rollout status deployment/datakru-app
```

---

## Security (what changed / what did not)

| Topic | Practice |
|--------|-----------|
| **Deploy surface** | Still **image + kubectl**; no need to disable this. Avoid running the app manually on the VM outside K8s. |
| **Secrets** | `mysql-secret`, `app-secret` stay in the cluster; never bake DB passwords or `SECRET_KEY` into the Docker image. |
| **Registry** | Public Docker Hub image can be pulled by anyone; security is **app auth + DB + ingress TLS**, not image secrecy. For private images use `datakru-registry-secret` (see `docs/APP-IMAGE-AND-SECRETS.md`). |
| **kubectl access** | Whoever has kubeconfig can exec into pods and read secrets — protect kubeconfig and use RBAC in production. |
| **Jobs API** | Session cookie required; users only see their own jobs. |

---

## Related docs

- [DEPLOY_WORKFLOW.md](DEPLOY_WORKFLOW.md) — full local → Git → Docker → cluster flow  
- [APP-IMAGE-AND-SECRETS.md](APP-IMAGE-AND-SECRETS.md) — ghcr.io and secrets  
- [k8s/TROUBLESHOOTING.md](../k8s/TROUBLESHOOTING.md) — Pending, ImagePullBackOff  
- [DATA_AGENT_ROADMAP.md](DATA_AGENT_ROADMAP.md) — jobs feature scope  
