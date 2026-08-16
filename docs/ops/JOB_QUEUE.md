# Job queue (Redis + RQ)

Async jobs (`run_async=true` on `POST /api/jobs`) are scheduled via
[`app/services/job_queue.py`](../../app/services/job_queue.py).

| Mode | When | Behavior |
|------|------|----------|
| **RQ** | `REDIS_URL` set (or `JOB_QUEUE_BACKEND=rq`) | Enqueue onto Redis; `datakru-worker` runs `run_job_by_id` |
| **BackgroundTasks** | No Redis (local/CI default) | FastAPI in-process tasks (jobs die if the app process exits) |

## Env

| Variable | Example | Notes |
|----------|---------|--------|
| `REDIS_URL` | `redis://redis:6379/0` | Enables RQ when set |
| `JOB_QUEUE_BACKEND` | `rq` or `background` | Force mode; optional |
| `JOB_QUEUE_TIMEOUT` | `1h` | RQ job timeout |
| `RQ_WORKER_NAME` | pod name | Optional worker identity |

Local (optional):

```bash
# Terminal 1
docker run --rm -p 6379:6379 redis:7-alpine

# Terminal 2
export REDIS_URL=redis://127.0.0.1:6379/0
export JOB_QUEUE_BACKEND=rq
python -m app.workers.job_worker

# Terminal 3 — app with same REDIS_URL
uvicorn app.main:app --reload
```

Or use the `redis` service in [`docker-compose.yml`](../../docker-compose.yml):

```bash
docker compose up -d redis
```

## Kubernetes

Resources in `k8s/base/`:

- `redis.yaml` — Redis Deployment + Service
- `worker-deployment.yaml` — RQ worker (same app image, shared uploads PVC)
- `job-queue-network-policies.yaml` — app/worker → Redis; worker → MySQL/MLflow/Marquez
- Prod patch `k8s/overlays/prod/app-redis-env.yaml` sets `REDIS_URL` on the API

After deploy:

```bash
kubectl -n datakru-prod get pods -l 'app in (redis,datakru-worker,datakru-app)'
kubectl -n datakru-prod logs -l app=datakru-worker -f
```

**Survive-restart smoke:** create an async job → `kubectl rollout restart deployment/datakru-app -n datakru-prod` → job should still reach `succeeded` (worker kept running).

Scripted checklist (run after worker image is live):

```bash
bash scripts/smoke_job_survive_restart.sh
```

See [JOB_SURVIVE_RESTART.md](JOB_SURVIVE_RESTART.md).

## Fallback

If Redis is down, the API logs an error and falls back to `BackgroundTasks` so create-job still works (degraded). Fix Redis/worker ASAP — do not rely on fallback in prod.
