# SMTP (Brevo) — welcome + consulting alerts

App sends mail when `SMTP_HOST` is set. Used for:

- Welcome email on register (`app/services/welcome_email.py`)
- Consulting inquiry alert to the founder (`app/services/consulting_notify.py`)

If SMTP is unset, registration and consulting still succeed; mail is skipped (logged).

## Env vars

| Variable | Example | Notes |
|----------|---------|--------|
| `SMTP_HOST` | `smtp-relay.brevo.com` | Required to enable send |
| `SMTP_PORT` | `587` | Default 587 |
| `SMTP_USER` | Brevo SMTP login | |
| `SMTP_PASSWORD` | Brevo SMTP key | |
| `SMTP_FROM` | `hello@datakru.com` | Verified sender address in Brevo |
| `SMTP_FROM_NAME` | `DataKru Team` | Inbox display name (default) |
| `SMTP_USE_TLS` | `true` | Default true |
| `PUBLIC_SITE_URL` | `https://datakru.com` | Links in welcome body |
| `CONSULTING_NOTIFY_TO` | founder email | Optional; consulting alerts only |

Local: copy from [`.env.example`](../../.env.example).

## Kubernetes (prod)

Create secret (do **not** commit values):

```bash
kubectl -n datakru-prod create secret generic smtp-secret \
  --from-literal=host='smtp-relay.brevo.com' \
  --from-literal=port='587' \
  --from-literal=user='YOUR_BREVO_SMTP_LOGIN' \
  --from-literal=password='YOUR_BREVO_SMTP_KEY' \
  --from-literal=from='hello@datakru.com'
```

Prod overlay mounts these as optional `SMTP_*` env on `datakru-app`
(`k8s/overlays/prod/app-smtp-env.yaml`). Pod starts even if the secret is missing;
create the secret, then restart the app deployment.

**Egress:** the namespace uses default-deny egress. Apply
`allow-app-smtp-egress` in [`k8s/base/network-policies.yaml`](../../k8s/base/network-policies.yaml)
(TCP 587/465 to the public internet) or welcome mail fails with `Connection refused`.

```bash
kubectl -n datakru-prod rollout restart deployment/datakru-app
```

## Verify

1. Register a throwaway account (or call `send_welcome_email` in a one-off shell).
2. Confirm inbox (and Brevo logs).
3. Submit a consulting form on `/pricing` and confirm founder alert if desired.

## Manual batch (fallback)

Until the secret is live: export new signups from DB/admin and send a short Brevo campaign
pointing to `https://datakru.com/docs#get-started` within 24h.
