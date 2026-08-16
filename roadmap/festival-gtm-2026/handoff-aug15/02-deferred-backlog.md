# Deferred backlog — pick up later

Priority when you resume (suggested order):

## P1 — quick polish
1. Redeploy **app + voice** so hybrid Disha UI + static pack are live (`03-deploy-resume.md`)
2. Optionally regenerate voice pack with Sarvam: `python scripts/generate_disha_voice_pack.py`
3. Brevo: authenticate `datakru.com` domain (SPF/DKIM)
4. UptimeRobot on `/health`
5. Rotate Sarvam API key if exposed in old SSH history; update `sarvam-secret`

## P2 — security / ops
6. Optional Cloudflare Turnstile keys
7. GA4 + DNS redirects confirmation
8. Re-check security headers / CSP with Metabase embeds

## P3 — product (post Aug 15 / Ganesh track)
9. Enable Sarvam STT for mic (optional)
10. MySQL `voice_events` for voice analytics (files stay on disk; no vector DB yet)
11. Harden Disha for Ganesh full demo
12. Shopkeeper festival demand E2E — **not** marketed until ready

## Do not claim until shipped
- Festival demand forecast live in-app
- Connectors / RBAC / Stripe / “fully AI analytics”
- Vector DB (not needed until semantic search over transcripts)
