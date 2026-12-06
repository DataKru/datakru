# Public site QA ship report — 2026-12-06

For the QA agent / founder review after prod rollout.

## Ship

| Item | Value |
|------|-------|
| Git | `bf8488f` on `main` (after hotfix from `17277b1`) |
| Image | `iamaditya010/datakru-app:release-20261206-bf8488f` |
| Deploy path | `docker save` → `scp` → `k3s ctr images import` → `kubectl set image` |
| Ingress | `datakru-www-redirect` applied |

## Local tests

```text
Ran 116 tests in ~21s
OK
```

Includes new `tests/test_public_site_qa_fixes.py` and updated `tests/test_blog_index.py` (Data Quality tag + Diwali / duplicates posts).

## Prod smoke

| Check | Result |
|-------|--------|
| `/health` | 200 |
| `/` | 200; meta claim "duplicate rows and missing values"; "Voice is not live yet"; footer Atlas + X (Twitter); no Atlas hero section |
| `/atlas` | 200; Early access; honest starter/free-form line; waitlist `source=atlas_waitlist`; no Cypher/PuppyGraph/multi-hop/context graph |
| `POST /api/atlas-waitlist` | 303 |
| `/cookies` | 200 |
| `/careers` | 404 HTML |
| `/contact` | 301 → `/support` |
| `/api` | 301 → `/api/reference` |
| `/api/reference` | 200; CSP allows `cdn.jsdelivr.net` + `cdnjs.cloudflare.com` |
| `/favicon.ico` | 301 → static |
| `/robots.txt` | Disallow `/auth/`, `/health` |
| `/sitemap.xml` | includes `/atlas`, `/cookies`, `/privacy`, `/support` |
| unknown HTML path | 404 "Page not found" + `noindex` |
| `/auth/login?next=/tools/quality` | hidden `next` preserved; Forgot password mailto |
| `/docs` | "seven tools" |
| `/static/brand/tokens.css` | `Cache-Control: public, max-age=3600, stale-while-revalidate=86400` |
| `www` → apex | 301 `https://datakru.com/` |

## Incidents during ship

1. Docker Hub push failed (`insufficient_scope`). Used k3s ctr import instead.
2. First image crashed: `FastAPI.__init__() got an unexpected keyword argument 'swagger_favicon_url'`. Rolled back within minutes, removed kwarg, redeployed.

## Not in this ship

- Full password-reset flow (SMTP secret exists; mailto contact path only)
- HSTS preload submission (live header has no `preload` directive yet)
- Blog image WebP compression / video weight / origin TTFB CDN
- ProxyHeaders trust hardening beyond current middleware

## HSTS preload readiness (subdomains)

HTTPS responses observed:

| Host | HTTPS |
|------|-------|
| datakru.com | 200 |
| www.datakru.com | 301 → apex |
| mlflow.datakru.com | 200 |
| metabase.datakru.com | 200 |
| marquez.datakru.com | 200 |
| api.marquez.datakru.com | 404 (TLS ok) |
| admin-auth.datakru.com | 404 (TLS ok) |

Live header today: `Strict-Transport-Security: max-age=31536000; includeSubDomains` — **missing `preload`**, so do **not** submit to hstspreload.org yet.
