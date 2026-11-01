# Aug 15 / Independence Day — handoff (pick up later)

**Saved:** 2026-08-16  
**Repo:** `dataengineeringapp`  
**Status:** Live beta is good enough for now. Polish items deferred.

Use this folder to resume without re-reading the whole chat.

---

## What’s live (done)

| Area | Status |
|------|--------|
| `/tools` unique page (six tools) | Shipped |
| `/docs` public links (no raw repo paths) | Shipped |
| SEO/OG on `/platform`, `/tools`, `/docs`, `/pricing` | Shipped |
| Beta signup AJAX (no raw JSON) | Shipped |
| Auth + beta-signup rate limits | Shipped |
| Security headers (app middleware) | Shipped |
| **Disha** naming + dashboard + homepage teaser | Shipped |
| Sarvam TTS greeting (`SARVAM_API_KEY` in k8s) | Live — `tts: sarvam` |
| App + voice deploy `release-20260814-3685ebd` | Live |
| Brevo SMTP welcome email | Live (basic then improved in code) |
| Honest positioning — festival forecast **Coming Ganesh** only | Shipped |

**Voice status check:**
```bash
curl -fsS https://datakru.com/voice-api/status
```
Expect `"tts":"sarvam"` and agent name Disha. ASR may still be off (`faster_whisper` / disabled) — text commands still work.

---

## What’s in code but may need a redeploy

Professional welcome email (**DataKru Team** + logo + Cursor-style HTML) was written **after** the Aug 14 image roll.

- Code: `app/services/welcome_email.py`, `app/services/smtp_mail.py`
- Logo: `https://datakru.com/static/brand/datakru-avatar-square.png`
- If inbox still looks old → rebuild/push **app only** (see [03-deploy-resume.md](03-deploy-resume.md))

---

## Deferred / fix later

### Product / eng
- [ ] Optional Sarvam STT (mic) — ASR may still be off
- [ ] Turnstile captcha (rate limits ship without it)
- [ ] Confirm CSP / Metabase embeds after headers tighten
- [ ] Authenticate `datakru.com` in Brevo (stop `*.brevosend.com` From)
- [ ] Regenerate static Disha pack with Sarvam (`python scripts/generate_disha_voice_pack.py`) if macOS-say pack sounds too synthetic
- [ ] MySQL `voice_events` analytics table (after hybrid UI ships)
- [ ] Post–Aug 15: festival demand forecast E2E for Ganesh (out of Aug 15 scope)

### Hybrid voice (implemented in code — redeploy app + voice)
- Static pack: `static/voice/disha/`
- Disk cache: `VOICE_CACHE_DIR` / `data/voice_cache`
- Dashboard: Welcome → Disha (Text/Voice) → First 15 minutes
- No vector DB yet — see `docs/ops/SARVAM_VOICE.md`

### Founder ops (from `02-you-vs-me.md` “You”)
- [ ] UptimeRobot on `https://datakru.com/health`
- [ ] Confirm GA4 `G-ME2H3EWKWC` is prod
- [ ] DNS http→https / www↔apex
- [ ] Rotate Sarvam key if it was pasted in SSH logs
- [ ] Publish posts from `05-aug15-launch-posts.md`
- [ ] Film teaser (`04-teaser-script-outline.md`)
- [ ] 2 commercial pitches

---

## Secrets already on cluster

| Secret | Namespace | Purpose |
|--------|-----------|---------|
| `sarvam-secret` | `datakru-prod` | `api-key` → Disha TTS |
| `smtp-secret` | `datakru-prod` | Brevo host/user/password/from |

Do **not** commit keys. Docs: `docs/ops/SARVAM_VOICE.md`, `docs/ops/SMTP_BREVO.md`.

---

## Canonical docs (don’t reinvent)

1. `roadmap/festival-gtm-2026/README.md`
2. `roadmap/festival-gtm-2026/02-you-vs-me.md`
3. `roadmap/festival-gtm-2026/05-aug15-launch-posts.md`
4. `docs/HONEST_POSITIONING.md`
5. `docs/ops/P0_FOUNDER_CHECKLIST.md`
6. `docs/DEPLOY_QUICK.md`
7. `reviews/aug_15_26_release/production_readiness_audit.md`

---

## Files in this folder

| File | Use when |
|------|----------|
| [README.md](README.md) | This overview |
| [01-shipped-checklist.md](01-shipped-checklist.md) | Tick what’s done |
| [02-deferred-backlog.md](02-deferred-backlog.md) | Next work session |
| [03-deploy-resume.md](03-deploy-resume.md) | Rebuild app / voice again |
| [04-verify-smoke.md](04-verify-smoke.md) | Health / Disha / email checks |

---

*Handoff written so a later agent or you can continue without chat history.*
