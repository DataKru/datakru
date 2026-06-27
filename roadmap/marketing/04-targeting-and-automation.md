# Targeting and automation

**Goal:** Automate **routing, scheduling, and scoring**—not **judgment** on enterprise deals or public voice.

## What to automate (recommended)

| Layer | Automate | Tool examples | DataKru hook |
|-------|----------|---------------|--------------|
| **Attribution** | UTM links on every post/email | GA4 | Already on site via `analytics.js` |
| **Publish** | Blog → scheduled LinkedIn | Typefully, Buffer, n8n | RSS or manual paste |
| **Signup alert** | New user → Slack/email to you | n8n, Zapier, GitHub Action on webhook | Extend `/api/beta-signup` or registration |
| **Welcome email** | Day 0 template | Resend, SendGrid, n8n | Beta + register |
| **ICP score** | Rule-based score from fields | Sheet formula or script reading YAML | [targeting-rules.yaml](targeting-rules.yaml) |
| **Lead list refresh** | Saved LinkedIn searches weekly | Sales Navigator + CSV export | Manual import to sheet |
| **Reminders** | “Follow up day 7” | Calendar, Notion, n8n | CRM stage |

## What to keep manual (required)

| Activity | Why |
|----------|-----|
| Enterprise first email / LinkedIn message | Reputation; no spam |
| Architecture sprint scope | Legal + trust |
| Pricing exceptions | — |
| Social replies that mention product limits | Honesty |
| Blog technical claims | Must match shipped product |

## Targeting model (two audiences)

### Persona: `practitioner` (PLG)

**Go after when**

- Title contains: analyst, analytics engineer, data engineer, ML engineer, founder (technical)
- Company size roughly 5–200 (startup/growth)
- Signals: posts about pandas, dbt, Airbyte, Excel hell, “first ML model”

**Automated actions**

- Add to “PLG nurture” list
- Send content UTMs for blog posts
- Do **not** auto-pitch $2k sprint

### Persona: `data_lead` (enterprise)

**Go after when**

- Title: Head of Data, Director of Analytics, CTO (small/mid), VP Data
- Company has warehouse or SaaS stack but small platform team
- Signals: hiring data engineers, legacy ETL, post-acquisition data mess

**Automated actions**

- Score ≥ threshold → “enterprise outreach” queue for **you** to personalize
- Suggest talk track: architecture sprint

## Scoring (implement in spreadsheet or script)

Use weights from [targeting-rules.yaml](targeting-rules.yaml):

```
score = sum(matched_positive_weights) - sum(matched_negative_weights)
```

| Score | Action |
|-------|--------|
| 0–39 | Ignore or PLG only |
| 40–59 | PLG nurture; light LinkedIn connect |
| 60–79 | Personalized outreach (enterprise template) |
| 80+ | Priority: email + intro hunt within 48h |

## GA4 audiences (automated targeting on-site)

Create in GA4 when traffic allows:

1. **Visited /pricing** + no register → remarketing (later, when ad budget exists)
2. **Registered** + no `/tools` hit in 7d → future email trigger (needs integration)
3. **Blog readers** → top content for next post topic

Until volume is low, weekly manual GA4 check is enough.

## n8n / Make starter flows (optional)

**Flow 1 — New registration**

`Webhook (app)` → `Send email (welcome)` → `Slack #datakru-leads`

*Requires:* small webhook in FastAPI on register (future) or daily cron export from DB.

**Flow 2 — Blog published**

`Git push blogs/*.md` → `Draft LinkedIn text` (AI node) → `Human approval` → `Schedule post`

**Flow 3 — Weekly digest**

`Cron Monday` → `Query signups last 7d` → `Email founder summary`

Start with **Flow 2 manual** (copy blog to Typefully); add webhooks when signups > ~10/week.

## UTM convention

| Parameter | Values |
|-----------|--------|
| `utm_source` | `linkedin`, `email`, `newsletter`, `community` |
| `utm_medium` | `social`, `outbound`, `organic` |
| `utm_campaign` | `blog-{slug}`, `sprint-q3`, `beta-welcome` |
| `utm_content` | `carousel`, `text`, `cta-pricing` |

## Review monthly

- Which `utm_campaign` drove `/auth/register`?
- Which persona filled enterprise pipeline?
- Turn off automations that feel spammy or get zero response.
