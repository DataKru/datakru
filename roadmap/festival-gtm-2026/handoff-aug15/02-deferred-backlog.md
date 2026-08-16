# Deferred backlog — pick up later

Priority when you resume (suggested order):

## P1 — quick polish
1. Redeploy app so professional welcome email is live (see `03-deploy-resume.md`)
2. Brevo: authenticate `datakru.com` domain (SPF/DKIM) so From isn’t `*.brevosend.com`
3. UptimeRobot on `/health`
4. Rotate Sarvam API key if exposed in old SSH history; update `sarvam-secret`

## P2 — security / ops
5. Optional Cloudflare Turnstile keys
6. GA4 + DNS redirects confirmation
7. Re-check security headers / CSP with Metabase embeds

## P3 — product (post Aug 15 / Ganesh track)
8. Enable Sarvam STT for mic (optional)
9. Harden Disha for Ganesh full demo
10. Shopkeeper festival demand E2E — **not** marketed until ready

## Do not claim until shipped
- Festival demand forecast live in-app
- Connectors / RBAC / Stripe / “fully AI analytics”
