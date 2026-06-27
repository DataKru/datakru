# Positioning and ICP

## Category

**Governed data engineering + lightweight MLOps** for teams that want lineage, jobs, and a path to ML **without** a Databricks-style lakehouse tax.

## Thesis

Your data, without the enterprise tax.

(DataKru voice: sentence case, concrete numbers, no “unlock synergies” copy. See [`redesign/datakru-redesign/docs/design-philosophy.md`](../redesign/datakru-redesign/docs/design-philosophy.md).)

## Year 1 motion (chosen)

**Mixed PLG + enterprise consulting:** free self-serve for practitioners; **revenue early from architecture sprints and implementation SOWs**, not self-serve billing.

## Ideal customer profiles

### PLG — practitioner

- **Who:** Analyst, lone data person, or engineer at a startup (5–50 people).
- **Job:** Turn messy files into repeatable pipelines; explore data; try a first ML experiment.
- **Why DataKru:** One place for quality → transform → pipeline → jobs → lineage → MLflow.
- **Acquisition:** Content, SEO, product signup, in-app “first pipeline in 15 minutes.”

### Enterprise — data lead / CTO

- **Who:** Company with existing warehouses or SaaS exports; architecture debt or no platform team.
- **Job:** Credible target architecture, governance, rollout—not another shelfware license.
- **Why DataKru:** OSS-aligned base layer + **founder-led architecture review** and build on top.
- **Acquisition:** Founder outreach, referrals, “$2k architecture sprint” as low-risk entry.

## Differentiators (repeat in all copy)

1. **Deterministic core** — YAML + pandas + FastAPI; mutations from code, not opaque ETL.
2. **Full lifecycle** — DE → jobs → lineage → BI hook → MLflow in one product surface.
3. **Human-in-the-loop agent** — Assistant proposes; user confirms; execution stays in tools (SLM later).
4. **Deployable story** — SaaS today; consulting can include dedicated k8s or hybrid.

## Competitive frame (honest)

| Alternative | DataKru angle |
|-------------|----------------|
| Databricks / Snowflake + Fivetran | Smaller teams, lower tax; upload-first then connectors |
| Airbyte + dbt Cloud | Integrated UI + jobs + lineage without stitching five vendors |
| Excel + scripts | Governed pipelines and lineage without hiring a platform group |
| Custom FastAPI scripts | Productized tools, ML Studio, Marquez, Metabase hooks |

We do **not** claim petabyte scale or real-time streaming in Year 1.

## Messaging snippets

**Home / ads**

- Run governed pipelines from upload to lineage—without a lakehouse bill.
- YAML under the hood. Buttons on top. Your team stays in control.

**Enterprise**

- We review your data architecture, restructure the plan, and build on an open-source base—not a black box.

**Developer**

- Same APIs and configs you’d write yourself—already wired to jobs, lineage, and MLflow.

## Anti-messages (do not use)

- “AI-powered everything” without deterministic execution story.
- “Enterprise-grade” without RBAC/audit shipped.
- Competing on Databricks feature parity.
