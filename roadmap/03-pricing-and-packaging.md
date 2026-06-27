# Pricing and packaging

## Tiers (customer-facing)

| Tier | Price | Status | Includes |
|------|-------|--------|----------|
| **Free (beta)** | $0 | **Live** | Core DE tools, jobs (fair-use), ML Studio (fair-use), lineage, beta feedback channel |
| **Pro / Team** | TBD ($50 or $100/mo) | **Coming soon — talk to us** | No public list price until beta learnings; waitlist via email |
| **Enterprise consulting** | **From $2,000** | **Live (sales-led)** | Architecture & restructure sprint; optional implementation SOW |

Site: [`templates/pages/pricing.html`](../templates/pages/pricing.html).

## Free tier — fair use (beta)

Documented limits for trust and abuse prevention. Implemented in [`app/utils/fair_use.py`](../app/utils/fair_use.py).

| Limit | Default | Env override |
|-------|---------|--------------|
| Max upload file size | 100 MB | `FAIR_USE_MAX_UPLOAD_BYTES` |
| Max storage per user | 2 GB | `FAIR_USE_MAX_STORAGE_BYTES_PER_USER` |
| Max concurrent running jobs | 2 | `FAIR_USE_MAX_CONCURRENT_JOBS` |
| Max jobs created per day | 50 | `FAIR_USE_MAX_JOBS_PER_DAY` |

Enterprise and future paid tiers override via account flags (manual until billing ships).

## Pro / Team (coming soon)

**Decision deferred** until ~20–30 active accounts and 5+ paid-intent conversations.

| Signal | Lean toward |
|--------|-------------|
| Median user solo, light jobs | **$50/mo** Individual |
| Teams need schedules, ML, Metabase embed, seats | **$100/mo** Team |
| Both segments strong | **$50 Individual / $100 Team** |

**Planned Pro capabilities (qualitative, no price on site yet):**

- Higher storage and job concurrency
- Scheduled test runs and pipeline jobs (when product ships)
- Priority email support
- Team workspace (when RBAC ships)

**CTA:** `aditya.padhi@datakru.com` or Support page — “Join the Pro waitlist.”

## Enterprise consulting — from $2,000

Fixed-scope **Architecture & restructure sprint** (1–2 weeks). Full playbook: [06-enterprise-consulting-playbook.md](06-enterprise-consulting-playbook.md).

**CTA:** Quick form on [`/pricing`](../templates/pages/pricing.html) (saved to DB; optional SMTP alert) or email `aditya.padhi@datakru.com`.

**Included in $2k:** interviews, current-state diagram, gap analysis vs DataKru, target reference architecture, prioritized backlog, security/tenancy notes, written report + readout.

**Not included:** hands-on pipeline build, custom connectors, 24/7 SLA — **Phase 2 SOW**.

## Decision log

| Date | Decision |
|------|----------|
| 2026-06-23 | Free core during beta; Pro price TBD; enterprise from $2k sprint |
| | |
