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

## 2. Pre-ship checks (prod-first — no dev host)

No separate staging website. Verify locally and/or manually on prod after rollout.

```bash
# Optional quick unit tests
.venv/bin/python -m unittest tests.test_stranger_activation -q
```

See [ops/DEV_ENVIRONMENT_DEFERRED.md](ops/DEV_ENVIRONMENT_DEFERRED.md) if you later add `datakru-dev` / a team staging URL.

## 3. Build and push (Apple Silicon → amd64 nodes)

```bash
docker build --platform linux/amd64 -f Dockerfile.prod -t ${REGISTRY}/datakru-app:${TAG} .
docker push ${REGISTRY}/datakru-app:${TAG}
```

## 4. Roll out on Kubernetes (this is still “direct” deploy — by image tag)

> **Shift releases that change volumes or init containers must use `kubectl apply -k`, not `set image`.**
> `set image` only swaps the image on the app Deployment; it does not update the worker or the new
> storage mounts. Follow [Shift storage release](#shift-storage-release-persistent-artifacts) below.

For image-only changes:

```bash
kubectl -n datakru-prod set image deployment/datakru-app \
  datakru-app=${REGISTRY}/datakru-app:${TAG}
kubectl -n datakru-prod set image deployment/datakru-worker \
  datakru-worker=${REGISTRY}/datakru-app:${TAG}

kubectl -n datakru-prod rollout status deployment/datakru-app --timeout=300s
kubectl -n datakru-prod rollout status deployment/datakru-worker --timeout=300s
```

Always keep the app and the worker on the **same** tag, and set `k8s/overlays/prod/kustomization.yaml` `newTag`
to it so Git matches the cluster (the overlay and the cluster drift when only `set image` is used).

**You are not blocked from deploying.** You deploy by **changing the image tag** on the Deployment, not by SSH-ing to the server and running `docker run`.

## 5. Confirm the pod is Running (required before `exec`)

```bash
kubectl -n datakru-prod get pods -l app=datakru-app
kubectl -n datakru-prod describe pod -l app=datakru-app | tail -30
```

If **STATUS is Pending** and you see **“pod does not have a host assigned”** when using `kubectl exec`:

- The scheduler has not placed the pod on a node yet (CPU/memory, PVC, or node issue).
- Fix scheduling first (see `k8s/TROUBLESHOOTING.md` → Pods stuck in Pending).
- Do **not** run migrations until at least one pod is **Running**.

## 6. Job tables migration (once per environment)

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

## 7. Smoke tests

```bash
bash scripts/smoke_prod.sh
bash scripts/smoke_stranger_public.sh
```

Or manually:

```bash
curl -fsS https://datakru.com/health
```

In browser (logged in):

- https://datakru.com/tools/jobs — list runs, start quality/pipeline job
- https://datakru.com/auth/dashboard — Assistant still works

## 8. Rollback

```bash
kubectl -n datakru-prod rollout undo deployment/datakru-app
kubectl -n datakru-prod rollout undo deployment/datakru-worker
kubectl -n datakru-prod rollout status deployment/datakru-app
kubectl -n datakru-prod rollout status deployment/datakru-worker
```

For the Shift storage release, see the rollback notes in the next section.

---

## Shift live model (optional, per-release check)

Model use is optional and off until a key exists. Before enabling it in prod see [SHIFT_LLM.md](SHIFT_LLM.md):

- [ ] `shift-llm-secret` (`api-key`) created in `datakru-prod`; never in the image, ConfigMap or repo.
- [ ] Prod overlay renders `SHIFT_LLM_*` on `datakru-app` only (`kubectl kustomize k8s/overlays/prod | rg SHIFT_LLM`).
- [ ] `allow-app-shift-llm-egress` is applied (otherwise `default-deny-egress` blocks the provider and Shift silently uses rules).
- [ ] After rollout: `kubectl -n datakru-prod exec deploy/datakru-app -- python -m app.services.shift.llm --check` shows `ready`, then
      one `--ping` shows `used_model: true`. A rules fallback is **not** a successful live check.
- [ ] Rollback = unset/delete the secret and restart: Shift continues on rules.

---

## Shift storage release (persistent artifacts)

**Why.** Shift writes `brief.csv`, `brief.json` and `quality.json` to
`output/user_{id}/shift/{workflow_id}/{run_id}/`. Before this release `/app/output`, `/app/static/reports`
and the app's lineage store lived on the container filesystem, so a pod replacement removed the files while the
database still pointed at them (Explore then failed). Now the app **and** the worker mount the existing
`app-uploads-pvc` at the same paths:

| Container path | PVC subPath | Content |
|---|---|---|
| `/app/uploads` | (root) | customer uploads, site leads, `lineage_data/` |
| `/app/output` | `output` | Shift artifacts, EDA output |
| `/app/static/reports` | `reports` | generated reports |
| `/app/mlartifacts` | `mlartifacts` | ML artifacts (unchanged) |

`LINEAGE_STORAGE_PATH=/app/uploads/lineage_data` is set for both, so the lineage store is shared and persistent.
An `init-storage` init container (root, same image) creates the directories and hands them to `appuser`.
The PVC is `ReadWriteOnce` on `local-path` (single Hetzner node): the app and worker are pinned to the volume's
node automatically, and both Deployments use `strategy: Recreate`. Do not scale either above one replica or
move to a multi-node cluster without switching to an RWX class.

If a saved artifact is ever missing, the API rebuilds it from the verified brief stored in the database (never
from newer input files), or returns HTTP 410 with an explanation. There are no database or schema changes in this release:
Shift tables are created by `Base.metadata.create_all` on startup, as before.

### A. Before the release (local)

```bash
export TAG=shift-persist-$(date +%Y%m%d)
.venv/bin/python -m unittest discover -s tests         # all tests must pass
python3 scripts/verify_image_context.py                 # image context contains no local data
sed -i '' "s/newTag: shift-persist-.*/newTag: ${TAG}/" k8s/overlays/prod/kustomization.yaml   # macOS sed
kubectl kustomize k8s/overlays/prod > /tmp/prod.yaml    # must render; app, worker and init image tags must match
grep -E 'image: iamaditya010/datakru-app' /tmp/prod.yaml | sort | uniq -c
docker build --platform linux/amd64 -f Dockerfile.prod -t iamaditya010/datakru-app:${TAG} .   # build guard fails on local data
docker push iamaditya010/datakru-app:${TAG}
```

### B. Migrate existing artifacts (run BEFORE the rollout, while the old pods are still up)

The old pod's `/app/output` is on its container filesystem and disappears when the pod is replaced.
The new mounts read from the PVC, so copy the old files into it first. These commands never overwrite existing files.

```bash
export KUBECONFIG=~/.kube/config-hetzner-tunnel
NS=datakru-prod

# 1) Check free space on the volume (copy needs roughly the size of /app/output + /app/static/reports)
kubectl -n $NS exec deploy/datakru-app -- sh -c 'du -sh /app/output /app/static/reports 2>/dev/null; df -h /app/uploads'

# 2) Optional off-cluster backup
kubectl -n $NS cp $(kubectl -n $NS get pod -l app=datakru-app -o name | head -1 | cut -d/ -f2):/app/output ./backup-output-$(date +%Y%m%d)

# 3) Copy generated files into the PVC sub-folders the new pods will mount
kubectl -n $NS exec deploy/datakru-app -- sh -c '
  set -e
  mkdir -p /app/uploads/output /app/uploads/reports /app/uploads/lineage_data
  [ -d /app/output ] && cp -an /app/output/. /app/uploads/output/
  [ -d /app/static/reports ] && cp -an /app/static/reports/. /app/uploads/reports/
  if [ -f /app/lineage_data/lineage.db ]; then
    if [ -f /app/uploads/lineage_data/lineage.db ]; then
      cp -an /app/lineage_data/lineage.db /app/uploads/lineage_data/lineage.app-pre-release.db   # kept for reference
    else
      cp -a /app/lineage_data/lineage.db /app/uploads/lineage_data/lineage.db
    fi
  fi
  ls /app/uploads/output | head'
```

If this step is skipped nothing verified is lost: briefs live in the database and the API rebuilds `brief.csv`,
`brief.json` and `quality.json` on first open. Only non-Shift generated files (old EDA HTML reports, ML scratch)
and the app-side lineage history would be gone.

### C. Roll out

```bash
kubectl diff -k k8s/overlays/prod | less      # review: images, init-storage, mounts, LINEAGE_STORAGE_PATH
kubectl apply -k k8s/overlays/prod
kubectl -n $NS rollout status deployment/datakru-app --timeout=300s
kubectl -n $NS rollout status deployment/datakru-worker --timeout=300s
```

### D. Verify storage

```bash
# same image on both
kubectl -n $NS get deploy datakru-app datakru-worker -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.spec.template.spec.containers[0].image}{"\n"}{end}'

# mounts exist and are writable by the app user, from the app and from the worker
for d in datakru-app datakru-worker; do
  kubectl -n $NS exec deploy/$d -- sh -c 'id -un; for p in /app/output /app/static/reports /app/uploads/lineage_data /app/uploads; do touch $p/.w && rm $p/.w && echo "writable $p"; done; echo $LINEAGE_STORAGE_PATH'
done

# a file written by the app is visible to the worker
kubectl -n $NS exec deploy/datakru-app    -- sh -c 'echo ok > /app/output/.shared-check'
kubectl -n $NS exec deploy/datakru-worker -- cat /app/output/.shared-check
kubectl -n $NS exec deploy/datakru-app    -- rm /app/output/.shared-check

# scheduler is running in the app pod
kubectl -n $NS logs deploy/datakru-app | grep -i "shift" | tail

# replacement test: artifacts survive pod deletion
kubectl -n $NS exec deploy/datakru-app -- sh -c 'find /app/output -name brief.csv | head -3'
kubectl -n $NS delete pod -l app=datakru-app && kubectl -n $NS rollout status deployment/datakru-app
kubectl -n $NS exec deploy/datakru-app -- sh -c 'find /app/output -name brief.csv | head -3'
```

Then in the browser: open a saved Shift workflow, **Evidence** (shows the brief CSV path), **Explore → Basic EDA**
on that CSV, and an older run from the run list.

### E. Rollback

```bash
kubectl -n $NS rollout undo deployment/datakru-app
kubectl -n $NS rollout undo deployment/datakru-worker
kubectl -n $NS rollout status deployment/datakru-app
kubectl -n $NS rollout status deployment/datakru-worker
```

- The PVC and everything on it are left untouched by a rollback (data is never deleted). Revert
  `newTag` in `k8s/overlays/prod/kustomization.yaml` (and the manifests) in Git so Git matches the cluster.
- The previous image does not mount `/app/output`, so runs created on the new version are not visible to it as files;
  they are still in the database, and rolling forward again re-exposes them.
- If the volume mounts themselves fail (for example `init-storage` cannot start), `kubectl -n $NS describe pod`
  shows the reason; `rollout undo` restores the previous pod spec.

### Known operational limits

- Single replica per Deployment, one node: the `local-path` volume is node-local, so a node loss needs the MySQL +
  PVC backups (`docs/ops/MYSQL_BACKUP_RESTORE.md`); briefs themselves can be rebuilt from MySQL.
- The PVC is 5Gi and shared by uploads, output and reports. Check `df -h /app/uploads` after the first week.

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
- [GIT_AND_GITHUB.md](GIT_AND_GITHUB.md) — **DataKru/datakru** only; do not use `iamadityapadhi/datakru`  
- [APP-IMAGE-AND-SECRETS.md](APP-IMAGE-AND-SECRETS.md) — ghcr.io and secrets  
- [k8s/TROUBLESHOOTING.md](../k8s/TROUBLESHOOTING.md) — Pending, ImagePullBackOff  
- [ops/MYSQL_BACKUP_RESTORE.md](ops/MYSQL_BACKUP_RESTORE.md) — backups + restore drill log  
- [ops/UPTIME_MONITORING.md](ops/UPTIME_MONITORING.md) — `/health` monitor  
- [ops/DEPLOY_LOG.md](ops/DEPLOY_LOG.md) — prod rollout history  
- [ops/DEV_ENVIRONMENT_DEFERRED.md](ops/DEV_ENVIRONMENT_DEFERRED.md) — no dev.datakru.com in release path  
- [DATA_AGENT_ROADMAP.md](DATA_AGENT_ROADMAP.md) — jobs feature scope  
