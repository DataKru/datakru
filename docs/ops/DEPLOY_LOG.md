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

## 2026-12-06 — Public site QA + Atlas waitlist
- Image: `iamaditya010/datakru-app:release-20261206-bf8488f` (git `bf8488f`; loaded via k3s ctr; Docker Hub push denied on Mac)
- First candidate `17277b1` CrashLoopBackOff on `swagger_favicon_url` (unsupported FastAPI kwarg); rolled back to `5d2b330`, then shipped hotfix
- Ingress: `datakru-www-redirect` created for `www.datakru.com` → `https://datakru.com$request_uri`
- Prod smoke: `/health` 200, `/atlas` 200, careers 404 HTML, contact→support, CSP allows jsDelivr/cdnjs, robots Disallow `/auth/` + `/health`, waitlist POST 303
- Note: live HSTS is `max-age=31536000; includeSubDomains` (no `preload` yet)

## 2026-12-06 — Lead JSON on uploads PVC
- Image: `iamaditya010/datakru-app:release-20261206-c8bd14a` (git `c8bd14a`; k3s ctr import)
- Paths: `uploads/site_leads/{atlas_waitlist,beta_signups,newsletter_subscribers}.json` on `app-uploads-pvc`
- Migrated existing `/app/data/atlas_waitlist.json` + `beta_signups.json` onto PVC before rollout; verified new waitlist write (`pvc.verify@example.com`) landed on PVC

## 2026-12-06 — Password reset (H4) + HSTS preload header (L2)
- Image: `iamaditya010/datakru-app:release-20261206-2775798` (git `2775798`; k3s ctr import)
- `/auth/forgot-password` + `/auth/reset-password`; table `password_reset_tokens` via create_all; Brevo SMTP
- ingress-nginx ConfigMap: `hsts-max-age=63072000`, `hsts-preload=true`; live header verified with `preload`
- **Not** submitted to hstspreload.org (needs founder yes after subdomain review)
