# Production security verification

Run after deploy or when completing [roadmap/10-wider-audience-ship-checklist.md](../roadmap/10-wider-audience-ship-checklist.md) **Security & secrets (prod)**.

## Automated (on the VM)

```bash
export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
cd /path/to/datakru-repo   # or copy scripts/verify_prod_security.sh to the server
bash scripts/verify_prod_security.sh
```

Checks:

- `SECRET_KEY`, `MYSQL_*` on `datakru-app` deployment use **secretKeyRef** (`app-secret`, `mysql-secret`)
- Pod `SECRET_KEY` is **not** the dev default string
- Ingress TLS hosts configured for app + observability
- No `mlflow.datakru.com` / `marquez.datakru.com` / `metabase.datakru.com` in `blogs/` or `marketing_home.html`

## App behavior (code)

| Control | Implementation |
|---------|----------------|
| Prod secret required | `app/utils/runtime_security.py` → `validate_production_config()` at startup when `ENVIRONMENT=production` |
| Session cookies | `HttpOnly` + `Secure` + `SameSite=Lax` via `session_cookie_params()` when `COOKIE_SECURE=true` or prod |
| CORS | `CORS_ALLOW_ORIGINS` env; prod default `https://datakru.com,https://www.datakru.com` |
| K8s | `k8s/overlays/prod/app-security-env.yaml`; DB/password only from secrets (no inline `DATABASE_URL`) |

## Manual (once per release)

1. **TLS:** `curl -fsS https://datakru.com/health` and `curl -fsS -o /dev/null -w '%{http_code}\n' https://datakru.com/` — expect 200 (use GET; `HEAD /` may return 405).
2. **Login cookie:** Browser DevTools → Application → Cookies → `session_token` → **HttpOnly**, **Secure** on HTTPS.
3. **Social / posts:** Do not link `mlflow.datakru.com`, `marquez.datakru.com`, `metabase.datakru.com` in public posts; product copy may say “MLflow-backed” without admin URLs ([marketing/distribution/01-per-publish-checklist.md](../roadmap/marketing/distribution/01-per-publish-checklist.md)).
4. **Apply k8s patch** (if not only `set image`):

   ```bash
   kubectl apply -k k8s/overlays/prod
   ```

## Log sign-off

| Check | Date | Who |
|-------|------|-----|
| `verify_prod_security.sh` pass | | |
| TLS curl OK | | |
| Login cookie Secure+HttpOnly | | |
