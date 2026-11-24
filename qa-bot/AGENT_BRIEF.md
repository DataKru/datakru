# DataKru QA agent brief — beta release

**Hand this file to a QA agent.** Goal: thoroughly verify production is safe for **small-scale marketing** (strangers can sign up and complete a first pipeline).

| Field | Value |
|-------|--------|
| **Target** | `https://datakru.com` |
| **Scope** | Live beta (upload-first DE tools + Disha). Not festival-demand AI. |
| **Pass bar** | All P0 fail → **block amplify**. P1 fail → note + ship social carefully. |
| **Honest claims** | See `docs/HONEST_POSITIONING.md` — do **not** expect RBAC, S3 connectors, cron schedules, or live festival forecast. |

---

## 0) How to run automated packs first

```bash
cd qa-bot
cp .env.example .env   # fill DATAKRU_BASE_URL; optional QA user + GOOGLE_API_KEY
./run.sh --pack scenarios/beta_release.yaml --api-only
./run.sh --pack scenarios/beta_release.yaml
# Optional visual review:
./run.sh --pack scenarios/beta_release.yaml --vision

# Also run repo smokes from dataengineeringapp/:
bash scripts/smoke_prod.sh
bash scripts/smoke_stranger_public.sh
```

Reports: `qa-bot/artifacts/reports/report-*.md`  
Screenshots: `qa-bot/artifacts/screenshots/`

Use a **dedicated QA account** on prod. Never commit credentials.

---

## 1) P0 — must pass (release / marketing gate)

### A. Ops / DNS / health

| ID | Check | Pass criteria |
|----|--------|----------------|
| A1 | `GET /health` | `200` + `{"status":"healthy"}` (JSON for curl) |
| A2 | `GET /health/db` | `200` + `database: connected` |
| A3 | Apex HTTPS | `curl -fsS -o /dev/null -w "%{http_code}" https://datakru.com/` → `200` (use **GET**, not HEAD) |
| A4 | HTTP→HTTPS apex | `http://datakru.com` → `308`/`301` → `https://datakru.com` |
| A5 | www→apex | `https://www.datakru.com` valid TLS + redirect to `https://datakru.com/` → final `200` |
| A6 | Voice status | `GET /voice-api/status` → `200`; note `tts` / `asr` (Sarvam expected on prod) |

### B. Public stranger path (no login)

| ID | Path | Pass criteria |
|----|------|----------------|
| B1 | `/` | Loads; CTA to register/start; beta honesty visible |
| B2 | `/docs` | Contains “First 15 minutes” + `#get-started` |
| B3 | `/docs#faq` | Fair-use / beta FAQ present |
| B4 | `/tools` | Six tools page (not a copy of `/platform`) |
| B5 | `/platform` | Loads; no broken layout |
| B6 | `/pricing` | Loads; Pro = waitlist language OK |
| B7 | `/support` | `hello@` or support path + link to docs guide |
| B8 | `/privacy` `/terms` | `200` |
| B9 | `/auth/register` `/auth/login` | `200`; forms usable |
| B10 | `/blogs` | Index loads; at least one post reachable |

### C. Honest positioning (fail = marketing risk)

Scan homepage + pricing + docs. **Fail** if the site claims any of these as **live today**:

- Team RBAC / shared workspace as shipped
- S3 / warehouse connectors as available now
- 24/7 SLA
- Scheduled/cron pipelines as working
- Festival demand / AI analytics as live (must say **Coming next** / Dussehra–Diwali teaser, or equivalent — not live)

**Pass** if upload-first + free beta + fair-use are clear.

### D. Auth + activation (logged-in QA user)

| ID | Check | Pass criteria |
|----|--------|----------------|
| D1 | Register throwaway **or** login QA user | Lands on dashboard |
| D2 | Dashboard | Shows **Disha**; first-pipeline nudge or “First 15 minutes” |
| D3 | Upload CSV | Small fixture upload succeeds |
| D4 | Quality or pipeline run | Completes or shows clear in-progress/error (no silent hang) |
| D5 | Jobs page `/tools/jobs` | Loads without 500 |
| D6 | Fair-use / error UX | Oversized or limit hit returns readable message (not raw stack) |
| D7 | Isolation | Second account cannot see QA user’s files (spot-check) |

### E. Disha (text path)

| ID | Check | Pass criteria |
|----|--------|----------------|
| E1 | `help` | Returns useful tool list / guidance |
| E2 | Hindi/Hinglish e.g. `mera data analyze karo` | Soft fail OK; must not 500 |
| E3 | Side-effect intent without confirm | Asks confirm before quality/pipeline |
| E4 | Anonymous `/voice-api/transcript` | `401` (or equivalent auth reject) |
| E5 | UI Send on dashboard | Run details update; no blank crash |

---

## 2) P1 — should pass within 48h of amplify

| ID | Check | Notes |
|----|--------|------|
| P1-1 | Welcome email on register | Inbox from Brevo / DataKru Team |
| P1-2 | GA4 | Homepage HTML contains `G-ME2H3EWKWC`; Realtime sees visit |
| P1-3 | SEO/OG | `/`, `/tools`, `/docs`, `/pricing` have title + og tags |
| P1-4 | Mobile viewport | Home + register usable at 390px width |
| P1-5 | Rate limit | Burst register/login returns `429` eventually (don’t DoS) |
| P1-6 | Voice greeting / Play | Static or Sarvam audio plays when Voice mode used |
| P1-7 | Lineage / ML pages | Load for logged-in user without 500 (features may be empty) |
| P1-8 | Atlas (when in the build) | See §7 — local pack must be green before push; prod after deploy |

---

## 3) P2 — known limits (document, don’t fail release)

| Item | Expected |
|------|----------|
| Long jobs | May fail if app pod restarts (worker Tier 2) |
| Schedules | Manual runs only |
| Festival AI | Teaser only for Dussehra / Diwali season; not live |
| Turnstile | Optional; rate limits alone are OK for small traffic |
| `/health` in browser | May be JSON until health-UI image is rolled; curl JSON is fine |

---

## 4) Manual E2E script (15 minutes — human or agent with browser)

1. Incognito → `https://datakru.com` → screenshot hero.
2. Click register → create `qa+<timestamp>@…` → confirm dashboard.
3. Follow `/docs#get-started` (or in-app nudge): upload sample CSV → quality → pipeline or job.
4. Open Disha → type `help` → type a quality command → confirm if asked.
5. Open `/support` → note contact path.
6. Logout → confirm protected tools redirect to login.
7. Write report: **PASS / FAIL / BLOCKERS** with URLs + screenshots.

Fixture: any small CSV (&lt;1 MB), e.g. 10 rows `id,name,amount`.

---

## 5) Report format (agent must return)

```markdown
# DataKru QA report — YYYY-MM-DD
Target: https://datakru.com
Verdict: PASS | PASS_WITH_NOTES | FAIL_BLOCK_MARKETING

## Automated
- Pack: beta_release.yaml — pass/fail counts
- smoke_prod.sh / smoke_stranger_public.sh — pass/fail

## P0 failures
- (id) what / evidence / severity

## P1 issues
- …

## Honest positioning
- PASS | FAIL (quotes)

## Activation
- Time to first success: ~N min
- Blockers: …

## Screenshots
- paths under artifacts/screenshots/
```

---

## 6) Related files

| File | Use |
|------|-----|
| `scenarios/beta_release.yaml` | Automated pack for this brief |
| `scenarios/full_smoke.yaml` | Shorter smoke + Disha |
| `scenarios/atlas_local.yaml` | Atlas context-graph gate (in-process) |
| `docs/HONEST_POSITIONING.md` | Claim audit |
| `docs/VOICE_TEST_MATRIX.md` | Deep voice matrix |
| `docs/GETTING_STARTED_STRANGERS.md` | Expected stranger path |
| `roadmap/10-wider-audience-ship-checklist.md` | Tier gates |
| `roadmap/atlas/04-build-sequence.md` | Atlas build lock |

---

## 7) Atlas context graph (pre-push + post-deploy)

Atlas is **roadmap / building**. Do **not** claim it on marketing pages as live until the ask screen ships. Do run this gate before every Atlas push.

### Local (required before push) — 100% pass

```bash
cd dataengineeringapp
.venv/bin/python -m unittest tests.test_atlas tests.test_atlas_api -v

cd qa-bot
./run.sh --pack scenarios/atlas_local.yaml --atlas-local
```

| ID | Check | Pass |
|----|--------|------|
| AT1 | `GET /api/atlas/pack` without cookie | `401` |
| AT2 | Pack with session | `auto_v0`, 3 starters, schema prompt |
| AT3 | `POST /api/atlas/refresh` synthetic | `succeeded`; nodes/edges/leads &gt; 0 |
| AT4 | Each starter × 5 asks | ≥ **4/5** return `status=ok`, evidence_path, why_sentence |
| AT5 | Motif leads | `person_no_consent` never appears |
| AT6 | Unknown free-text | `status=rephrase` (or validated Cypher if LLM key set) |
| AT7 | `POST /api/jobs` `atlas_refresh` | `201` + `succeeded` |

### Prod (after deploy only)

With `DATAKRU_SESSION_COOKIE` set, hit the same endpoints on `https://datakru.com`. Until `/api/atlas` is live, skip prod Atlas checks — do not fail the marketing P0 gate on missing Atlas.

Honest positioning: Atlas / “context engine” is building. Starters + paths are the v1 product; PuppyGraph free-text execute may still be pending.

---

*Created for beta marketing gate — keep P0 green before social amplify.*
