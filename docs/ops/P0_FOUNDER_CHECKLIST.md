# P0 founder actions (cannot be done from the repo alone)

Engineering completed the code side of P0 (see [DEVELOPMENT_TASKS.md](../DEVELOPMENT_TASKS.md)).
Finish these on your machine / accounts — usually under 30 minutes.

**One-pager:** [TRUST_OPS_P0.md](TRUST_OPS_P0.md)

## 1. Brevo SMTP secret (welcome email)

Prereq: Brevo account + verified sender `hello@datakru.com` (or your chosen FROM).

```bash
kubectl -n datakru-prod create secret generic smtp-secret \
  --from-literal=host='smtp-relay.brevo.com' \
  --from-literal=port='587' \
  --from-literal=user='YOUR_BREVO_SMTP_LOGIN' \
  --from-literal=password='YOUR_BREVO_SMTP_KEY' \
  --from-literal=from='hello@datakru.com'

# Ensure SMTP egress NetworkPolicy is applied (see SMTP_BREVO.md)
kubectl -n datakru-prod rollout restart deployment/datakru-app
```

Verify: register a throwaway user on https://datakru.com/auth/register → inbox.
Full detail: [SMTP_BREVO.md](SMTP_BREVO.md).

- [ ] Secret created
- [ ] App restarted
- [ ] Welcome email received

## 2. UptimeRobot

1. https://uptimerobot.com/ → HTTP(s) monitor  
2. URL: `https://datakru.com/health` · interval 5 min · alert = your email  
3. Optional later: second monitor for `https://datakru.com/health/db` (after image with that route is live)  
4. Fill the sign-off table in [UPTIME_MONITORING.md](UPTIME_MONITORING.md)

- [ ] Monitor created and **Up**
- [ ] Sign-off table filled

## 3. Deploy health/db + readiness probe

Code + k8s base readiness now use `/health/db`. After you build/push/roll the app image:

```bash
bash scripts/smoke_prod.sh
bash scripts/smoke_stranger_public.sh
curl -fsS https://datakru.com/health/db
```

Note the date in [DEPLOY_LOG.md](DEPLOY_LOG.md) and tick stranger smoke in [../goal/07-pending-list.md](../../goal/07-pending-list.md).

- [ ] Image with health router deployed
- [ ] `/health/db` returns 200
- [ ] Stranger smoke re-run; date noted

## 4. Tier 1 founder sign-off

Open [roadmap/10-wider-audience-ship-checklist.md](../../roadmap/10-wider-audience-ship-checklist.md) and mark Tier 1 complete when 1–3 above are done.

- [ ] Tier 1 signed off

## 5. Sarvam (Disha voice) — Aug 15

See [SARVAM_VOICE.md](SARVAM_VOICE.md).

```bash
kubectl -n datakru-prod create secret generic sarvam-secret \
  --from-literal=api-key='YOUR_SARVAM_API_KEY'
# Uncomment secretKeyRef in k8s/base/voice-service.yaml, rebuild/push voice image, roll out
```

- [ ] Sarvam account + key in k8s
- [ ] Dashboard greeting speaks when key present; text works without

## 6. Security / spam (optional Turnstile)

App rate limits ship without captcha. Optional: Cloudflare Turnstile keys as `TURNSTILE_SITE_KEY` + `TURNSTILE_SECRET_KEY`. Details: [SECURITY_HEADERS.md](SECURITY_HEADERS.md).

- [ ] (Optional) Turnstile keys wired
- [ ] Confirm Cloudflare/ingress still send HSTS on all HTTPS responses
