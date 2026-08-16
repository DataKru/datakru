# DataKru Atlas

**Status:** Concept / pre-build  
**As of:** 2026-07-29  
**Parent product:** [DataKru Core](../01-product-state.md) (pipelines → jobs → OpenLineage → MLflow)

## One sentence

Ingest messy market + CRM + intent data → map to a domain ontology → multi-hop **context graph** finds **who is about to buy** and **why**.

## Positioning

| | DataKru Core | DataKru Atlas |
|--|--------------|---------------|
| Job | Governed pipelines without a lakehouse | High-intent leads via link analysis |
| Hero path | Upload → pipeline → jobs → lineage | Sources → ontology → graph → lead board |
| Tech accent | OpenLineage / Marquez / MLflow | **PuppyGraph** (query tables as graph) |
| First ICP | Lone data person / small team | Car & bike dealers, aggregators |
| Next vertical | — | Real estate brokers / aggregators |

**Do not sell PuppyGraph.** Sell: *we find buyers from connected market signals.* PuppyGraph is the investigation engine under the hood.

**Vs Palantir:** Verticalized link analysis for revenue teams (SMB–mid), not Gotham. Fixed ontology packs + lead outcomes—not a general ops workbench.

## Index

| Doc | Purpose |
|-----|---------|
| [01-product-overview.md](01-product-overview.md) | Product definition, packaging, risks |
| [02-architecture.md](02-architecture.md) | Stack layers; where PuppyGraph sits |
| [03-ontology-auto.md](03-ontology-auto.md) | Car/bike entities, edges, intent motifs |
| [04-build-sequence.md](04-build-sequence.md) | MVP → dealer pilot timeline |
| [05-real-estate-pack.md](05-real-estate-pack.md) | Second vertical (same engine, new pack) |
| [06-dealer-pilot-pitch.md](06-dealer-pilot-pitch.md) | One-pager for first auto pilot |

## Relationship to existing roadmap

- Core trust / PLG stays primary until Tier-1 ship gates are green — see [11-moat-trust-e2e.md](../11-moat-trust-e2e.md).
- Atlas is an **add-on SKU / product line**, not a replacement for the golden path.
- Architecture sprints ([06-enterprise-consulting-playbook.md](../06-enterprise-consulting-playbook.md)) can install Auto ontology → first lead board.
