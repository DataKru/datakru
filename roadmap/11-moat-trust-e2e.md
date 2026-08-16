# Moat, trust, and the end-to-end flow

**As of:** 2026-07-24  
**Complements:** [02-positioning-and-icp.md](02-positioning-and-icp.md) · [04-go-to-market.md](04-go-to-market.md)

## One sentence we own

Governed pipelines from upload to lineage to ML—without a lakehouse bill.

## Moat (three layers)

1. **Integrated governed lifecycle** — quality → YAML transforms → pipeline → jobs → OpenLineage/Marquez → MLflow on one surface (deterministic core, not AI soup).
2. **Speed for the ICP** — lone data person / small team (5–50): first governed pipeline in ~15 minutes.
3. **Hybrid distribution** — free PLG + founder-led **$2k architecture sprints** (hard for lakehouse vendors and pure consultancies to copy together).

**Not the moat yet:** connectors, RBAC, schedules, assistant hype, Metabase alone.

## Trust order

1. Honesty (upload-only, beta limits, no team RBAC until shipped)
2. Golden-path reliability (worker survives restart; lineage START+COMPLETE; health + backups)
3. Proof (case study, sprints delivered, activation measured)
4. Team governance (RBAC + audit) — then use “team trust” language

Until 2–3 are solid: trust us for a **personal sandbox + consulting path**, not “platform of record.”

## Competitive slide (use this)

Scripts / Excel · Airbyte+dbt stitch · hire a platform team · Databricks *if they already have budget*.

Never: WebEngage, MoEngage, Customer.io.

## What we do next

See [goal/07-pending-list.md](../goal/07-pending-list.md) and commercial kits in [marketing/commercial/](marketing/commercial/).
