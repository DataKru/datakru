# DataKru Festival GTM — Aug 15 → Ganesh → Dussehra → Diwali

**Status:** Locked 2026-08-09  
**Product agent:** DataKru’s **Disha**

## Verdict

~**9 weeks** from Aug 15 → Dussehra user open is enough **if** scope stays tight: upload CSV → top-N festival demand → Disha EN/HI. “Every language” = **marketing teaser video**, not shipping every Indic language in prod on day one.

```mermaid
flowchart LR
  Aug15[Aug15_LivePlusTeaser]
  GC[Sep14_Ganesh_FullDemo]
  Build[Build_and_Test]
  Dussehra[Oct16_OpenUsers]
  Diwali[Nov8_PeakStory]
  Aug15 --> GC --> Build --> Dussehra --> Diwali
```

| Beat | Date (2026) | Gap from Aug 15 | What ships / shows |
|------|-------------|-----------------|-------------------|
| **Independence Day** | Sat 15 Aug | — | **Full existing platform live** + **Disha voice greeting**. Teaser only for forecast. |
| **Ganesh Chaturthi** | Mon ~14 Sep | ~30 days | **Full demo** (voice + shopkeeper forecast path on real build). |
| **Dussehra window** | ~16–17 Oct (confirm tithi; some calendars ~20 Oct) | ~63 days (~9 weeks) | **Open to users** — pilot / early access for AI analytics. |
| **Diwali** | Sun ~8 Nov | ~85 days | Peak campaign with proven use case. |

**Is ~2 months enough?** Yes for a focused shopkeeper E2E + a few merchant pilots. Not enough for connectors + all languages + full autonomous agent. EN + Hindi first; more languages after Dussehra.

---

## Phase 1 — Aug 15 (live + tease)

**Live for use**

1. Entire existing DataKru beta platform
2. Disha voice AI greeting (*Hello {Name}. I’m Disha — DataKru’s data agent…*) via Sarvam (EN + HI)

**Teaser (video / site / social — not the product yet)**

- Shopkeeper asks Disha for festival forecast (clips in **multiple languages** for reach)
- Disha starts to answer → **cut / freeze**
- End card: **Coming Ganesh Chaturthi**

Do **not** imply forecast already works in the app on Aug 15.

**Site / ops P0** (from Gemini audit + founder checklist): fix `/tools`, `/docs` links, SEO/OG, beta-signup UX, rate limits, Brevo SMTP, UptimeRobot, health/db deploy. See [02-you-vs-me.md](02-you-vs-me.md).

---

## Phase 2 — Ganesh Chaturthi (~14 Sep): Full demo

- Full demo video + early-access product path: upload sales history → Disha → top-N items + units for a festival horizon
- Waitlist → convert Aug 15 signups
- Invite-only / pilot until Dussehra if quality needs more weeks

---

## Phase 3 — Build & test (Sep → mid-Oct)

~4–5 weeks Ganesh → Dussehra: accuracy, UX, fair-use, Hindi/EN voice, merchant pilots.

**North-star utterance:**  
*“Disha, top 10 items and how many we’ll need for Diwali.”*

---

## Phase 4 — Dussehra (~16–17 Oct): Take users

- Open AI analytics / festival demand to real users (soft launch)
- Support habit; fix fast
- Festival calendar content continues

---

## Phase 5 — Diwali (~8 Nov): Peak

- Market with real user / pilot proof
- Same shopkeeper story, now live

---

## Festival content rhythm

Each date = **content + milestone**, not a full product release every time:

- **15 Aug** — Live + teaser  
- **Ganesh** — Full demo  
- **Navratri / Dussehra** — Open users  
- **Diwali** — Peak story  
- Later: regional festivals = language/locale expansion posts  

---

## Agent naming & legal hygiene

- Always **DataKru’s Disha** / **Disha by DataKru**
- Quick India IP / USPTO / Google search for “Disha” in software/AI before paid ads
- Fallback if conflict: **Kruti** or **DishaKru**
- Not legal advice — parent-brand attachment keeps risk low for an in-product persona

---

## Success criteria

| Beat | Done when |
|------|-----------|
| **Aug 15** | Platform live; Disha greets; teaser live; no forecast-overclaim in product |
| **Ganesh** | Full demo real (not mock numbers) |
| **Dussehra** | Users can try shopkeeper forecast path |
| **Diwali** | Marketing matches a tested product |

---

## Out of scope for Aug 15

- Live festival demand forecast in-app  
- Every Indian language in product (teaser video only)  
- Connectors / RBAC / Stripe / “fully AI platform” as current state  
- Claiming agent-driven top-N demand forecast as shipped  

**Honest Aug 15 E2E instead:** upload → Disha greets → quality / pipeline / lineage / EDA (spoken replies).
