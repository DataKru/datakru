# Job survive-restart smoke

**Purpose:** Prove `datakru-worker` keeps pipeline/quality jobs alive when the **app** pod restarts.

**Prereq:** Redis + `datakru-worker` running in `datakru-prod` ([JOB_QUEUE.md](JOB_QUEUE.md)).

## Manual steps

1. Sign in on https://datakru.com and upload a small CSV (or use an existing file path).
2. Start an async job (Jobs UI or API):

```bash
# Replace COOKIE and FILE_PATH
curl -sS -X POST 'https://datakru.com/api/jobs?run_async=true' \
  -H 'Content-Type: application/json' \
  -H "Cookie: $COOKIE" \
  -d '{"job_type":"pipeline","parameters":{"file_path":"FILE_PATH"}}'
```

3. Note `job_id` from the response.
4. Restart the API only:

```bash
kubectl -n datakru-prod rollout restart deployment/datakru-app
kubectl -n datakru-prod rollout status deployment/datakru-app
kubectl -n datakru-prod get pods -l 'app in (redis,datakru-worker,datakru-app)'
```

5. Poll until `succeeded` (worker must still be Running):

```bash
curl -sS "https://datakru.com/api/jobs/$JOB_ID" -H "Cookie: $COOKIE"
```

6. Confirm lineage: open `/tools/lineage` or Marquez; OpenLineage `runId` should equal `job_id`.

## Sign-off

| Check | Date | OK |
|-------|------|----|
| Worker pod Running during app restart | | [ ] |
| Job reached `succeeded` | | [ ] |
| Lineage run visible for that `job_id` | | [ ] |

Log in [DEPLOY_LOG.md](DEPLOY_LOG.md) when done.
