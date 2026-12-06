# Security headers — Aug 15 2026

## What the app sets (code)

`app/utils/security_headers.py` middleware on the FastAPI app:

| Header | Value |
|--------|--------|
| `X-Frame-Options` | `DENY` |
| `X-Content-Type-Options` | `nosniff` |
| `Referrer-Policy` | `strict-origin-when-cross-origin` |
| `Permissions-Policy` | camera/geolocation off (no deprecated `interest-cohort`) |
| `Strict-Transport-Security` | `max-age=63072000; includeSubDomains; preload` when HTTPS / `X-Forwarded-Proto: https` (always set, not setdefault) |
| `Content-Security-Policy` | baseline allowing self, GA4, Google Fonts, Turnstile, jsDelivr (Swagger UI), cdnjs (highlight.js); override via `CONTENT_SECURITY_POLICY` env (`off` to disable) |

Slash redirects: `ProxyHeadersMiddleware` + `HttpsLocationMiddleware` keep `Location` on HTTPS and use `308` for trailing-slash canonicalisation.

## What nginx / deploy templates already set

`deploy/nginx/datakru-https.conf.template` already adds HSTS, X-Frame-Options, nosniff, XSS-Protection.

## Founder / edge TODO (cannot finish from repo alone)

- [x] **k8s ingress-nginx HSTS:** ConfigMap patch in `k8s/base/ingress-nginx-hsts-configmap-patch.yaml` (`hsts-max-age=63072000`, `hsts-preload=true`). Apply on the cluster; do **not** submit to hstspreload.org until founder confirms every subdomain stays on HTTPS.
- [ ] **Cloudflare:** If Cloudflare sits in front later, mirror the same HSTS string there.
- [ ] **CSP tighten:** After launch, review browser console for blocked Metabase embeds / third-party scripts; set `CONTENT_SECURITY_POLICY` in k8s if needed.
- [ ] **Turnstile:** Create Cloudflare Turnstile site keys → set `TURNSTILE_SITE_KEY` + `TURNSTILE_SECRET_KEY` on the app. Until then, app-level rate limits protect register/login/beta-signup.

## Rate limits (app)

`app/utils/rate_limit.py` — in-memory per-pod sliding window on POST:

- `/auth/register`, `/api/auth/register`, `/api/beta-signup`
- `/auth/login`, `/api/auth/token`, `/auth/token`

Disable for local load tests: `RATE_LIMIT_DISABLED=true`.
