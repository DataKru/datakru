# Production deploy log

Record each prod rollout here (no mystery server-only hotfixes). Follow [DEPLOY_RELEASE_CHECKLIST.md](../DEPLOY_RELEASE_CHECKLIST.md).

| Date (UTC) | App image tag | Git SHA (short) | Who | Staging smoke? | Prod smoke? | Notes |
|------------|---------------|-----------------|-----|----------------|-------------|-------|
| 2026-06-27 | v1.02 | 892d555+ | founder | | yes | Trust/pricing v1.01; security env + verify_prod_security |
| 2026-06-27 | release-20260627-5b5e681 | 5b5e681 | founder | | yes | Wider audience trust, consulting form |
| 2026-07-23 | *(no new image)* | — | agent | | yes | Pre-deploy smoke: `/health` OK; `/health/db` **404** until health-router image |
| 2026-07-24 | *(no new image)* | — | agent | | yes | Stranger public smoke **passed**; `/health` 200; `/health/db` still **404** |

**Last prod image (update after each deploy):**

```bash
kubectl -n datakru-prod get deployment datakru-app \
  -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'
```

## 2026-11-24 — Atlas v1 API on prod
- Image: `iamaditya010/datakru-app:release-20261124-5d2b330` (loaded via k3s ctr; Hub push not used — Mac not logged in)
- Verified: `/health` healthy, `/api/atlas/pack` → 401
