# Metrics and milestones

## Year 1 targets (directional)

| Metric | H1 target | Year-end target |
|--------|-----------|-----------------|
| Registered accounts | 100+ | 300+ |
| Weekly active tool users | 15+ | 40+ |
| Activation (pipeline or job in 7d) | 25% of new signups | 35% |
| Architecture sprints sold | 2 | 6+ |
| Sprints delivered | 1 | 5+ |
| Follow-on SOW revenue | $5k+ | $25k+ |
| Production incidents (sev-1) | 0 | ≤2 with postmortems |

Adjust after Q1 real data.

## Weekly founder review (30 min)

1. **Funnel:** signups, activations, WAU (GA4 + DB query if needed)
2. **Product:** deploys, failed jobs, support emails
3. **Pipeline:** enterprise calls, proposals out, sprints in progress
4. **Content:** what shipped this week; next post date
5. **One decision:** what to cut or double down

## Activation definition

User completes **either**:

- Successful pipeline run (sync or job), or
- Job in `succeeded` status (quality, pipeline, or ML type)

Track in analytics events when instrumented; until then, sample from DB/logs weekly.

## Enterprise pipeline stages

| Stage | Definition |
|-------|------------|
| Lead | Inbound or outbound interest |
| Discovery | 30-min call held |
| Proposal | $2k SOW sent |
| Committed | SOW signed / invoice sent |
| Delivered | Final report + readout done |
| Expand | Phase 2 SOW discussed |

## Reliability metrics

| Metric | Source |
|--------|--------|
| `GET /health` uptime | External ping or k8s probes |
| Job success rate | `jobs` table by status |
| Deploy frequency | Git tags / rollout log |
| p95 job duration | `duration_seconds` on standard pipeline jobs |

## Milestones (celebrate)

- [ ] First stranger activation without founder help
- [ ] First architecture sprint paid
- [ ] First Phase 2 SOW signed
- [ ] First public case study
- [ ] CI green for 30 consecutive days

## Dashboard (minimal)

Until proper BI: weekly CSV or Notion with columns:

`week_ending | signups | wau | activations | sprint_stage | notes`
