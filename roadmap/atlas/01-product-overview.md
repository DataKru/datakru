# Atlas — product overview

**As of:** 2026-11-24. v1 interface locked: text-to-Cypher. Build order is in [04-build-sequence.md](04-build-sequence.md).

## What it is

**DataKru Atlas** — context graph for high-intent leads.

A vertical intelligence product on top of DataKru’s data plane:

1. Connect CRM, website/app events, inventory (CSV first, connectors later).
2. Map columns → domain ontology (wizard / YAML).
3. Keep node/edge as normal tables; **PuppyGraph** runs multi-hop queries.
4. **Ask:** text-to-Cypher over that ontology. The user types a question and gets the people plus the evidence path. Three starter questions ship as chips.
5. Feedback: sold / not sold → reweight intent motifs. After the first pilot, not in v1.

## What it is not

- Not a replacement for OpenLineage / Marquez lineage UX.
- Not a general Palantir Foundry clone.
- Not “graph database for data engineers” as the pitch.
- Not cold outreach spam over scraped personal data (consent + licensed sources only).

## Packaging inside DataKru

| SKU | Includes | Notes |
|-----|----------|--------|
| **DataKru Core** | Pipelines, quality, jobs, lineage, ML Studio | Current product |
| **DataKru Atlas** | Ontology packs + PuppyGraph layer + lead app | Add-on / separate SKU |
| **Architecture sprint** | Map CRM/events → Auto ontology → first lead board (~2 weeks) | Fits $2k sprint path |

**Pricing sketch (TBD):** Core seats + Atlas platform fee and/or per qualified lead for dealers.

## Buyer (auto, first)

- Dealers (car & bike)
- OEM regional / area teams
- Aggregators / marketplaces
- Lenders / insurers who buy or qualify leads

**Job to be done:** Show people/households likely to buy in 30–90 days—and the evidence path.

## Moat angle

- DataKru owns **prep + trust** (quality, jobs, lineage on the tables that feed the graph).
- Atlas owns **ontology + motifs + lead UX**.
- Hard to copy as “just PuppyGraph” or “just a CRM score”—the pack + refresh jobs + explainable paths are the product.

## Risks (design around now)

| Risk | Mitigation |
|------|------------|
| Empty graph without events + inventory + CRM | Pilot = data partnership first; demo dataset for sales |
| Privacy / DPDP | Consent, purpose limitation; first-party + licensed third-party only |
| Cold start | Motif templates + synthetic demo so product demos before full integrate |
| Distraction from Core trust gates | Atlas stays concept until Core Tier-1 / sprint proof path is healthy |

## Success for v0

- One dealer pilot with real CRM + site events (or inventory).
- A salesperson asks a question in their own words each week and can read the path.
- Written case note → feeds commercial kit later.
