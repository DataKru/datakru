# You vs Me — Festival GTM checklists

## Me (engineering) — through Aug 15

- [x] Rewrite `/tools` (six tools; not a copy of `/platform`)
- [x] Fix `/docs` — remove or web-enable raw repo markdown links
- [x] SEO / canonical / OG / Twitter on `/platform`, `/tools`, `/docs`, `/pricing`
- [x] Newsletter `/api/beta-signup`: AJAX or redirect (no raw JSON UX)
- [x] Rate-limit (+ Turnstile if keys provided) on register / login / beta-signup
- [x] Security headers check (HSTS, X-Frame-Options, nosniff, CSP baseline)
- [x] Disha naming in dashboard + honest copy; festive teaser line
- [x] Sarvam TTS greeting + EN/HI spoken replies; optional STT; fail-soft without key
- [x] Draft Independence Day posts + teaser script outline
- [x] Update [production_readiness_audit.md](../../reviews/aug_15_26_release/production_readiness_audit.md) as items land



## You (founder) — through Aug 15

- [x] Brevo `smtp-secret` in `datakru-prod` + verify welcome email ([P0_FOUNDER_CHECKLIST.md](../../docs/ops/P0_FOUNDER_CHECKLIST.md))
- [x] UptimeRobot on `https://datakru.com/health` + sign-off
- [x] Build/push/roll app (+ voice) images; `/health/db` 200; smoke scripts
- [x] Sarvam account + API key → k8s secret ([SARVAM_VOICE.md](../../docs/ops/SARVAM_VOICE.md))
- [ ] Confirm GA4 `G-ME2H3EWKWC` is production `datakru.com`
- [ ] DNS: http→https and www↔apex
- [ ] Turnstile keys (if using captcha) — rate limits ship without them; see [SECURITY_HEADERS.md](../../docs/ops/SECURITY_HEADERS.md)
- [ ] 15–30 min “Disha” trademark / name search (software/AI)
- [ ] Aug 15 blast (LinkedIn / X / communities) + UTMs — drafts in [05-aug15-launch-posts.md](05-aug15-launch-posts.md)
- [ ] **2 commercial pitches** ([marketing/commercial/](../marketing/commercial/))
- [ ] Film multilingual teaser (shopkeeper → forecast ask → stop → Coming Ganesh)



## After Aug 15



### Me

- [ ] Harden voice for Ganesh full demo
- [ ] Shopkeeper festival demand E2E + Disha intent
- [ ] Test loop with merchant feedback → Dussehra open



### You

- [ ] Festival posts every beat
- [ ] Recruit 2–3 shopkeepers for pilot
- [ ] Ganesh demo publish / waitlist
- [ ] Open users at Dussehra (~16–17 Oct)
- [ ] Diwali peak campaign when product is proven