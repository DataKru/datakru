# Atlas — architecture

**As of:** 2026-07-29

## Palantir-style stack (Foundry-lite)

```text
Sources → DataKru pipelines (quality, jobs, lineage)
                ↓
     Clean node / edge tables (Postgres or Iceberg later)
                ↓
           PuppyGraph (Cypher / Gremlin)
                ↓
      Atlas Lead App (scores + explanations + export)
```

| Layer | Role | Owner |
|-------|------|--------|
| **1. Ingest & trust** | Upload/connectors, quality, jobs, OpenLineage | DataKru Core |
| **2. Ontology** | Domain objects + mapping from source columns | Atlas config (YAML/UI) |
| **3. Context graph** | Multi-hop “paths that mean intent” | **PuppyGraph** |
| **4. Applications** | Lead inbox, explain-why, alerts, CRM export | Atlas UI / API |

## Why PuppyGraph here (not for Core lineage)

| Fit | Why |
|-----|-----|
| Multi-hop lead finding | Person → sessions → models → inventory → dealer |
| Zero-ETL graph | Node/edge stay as tables DataKru already writes |
| Hide graph literacy | Atlas UI wraps Cypher; dealers never see it |
| Scale later | Aggregator on a lakehouse can point PuppyGraph at their tables |

**Not used as:** OpenLineage store, job orchestrator, glossary/CRM of record.

## Data contracts (conceptual)

Pipelines materialize (names TBD):

- `atlas_nodes_*` — one table per entity type or a typed `nodes(id, type, props_json, updated_at)`
- `atlas_edges_*` — `edges(src_id, edge_type, dst_id, props_json, observed_at)`
- `atlas_leads` — scored output for the UI (`person_id`, `score`, `motif_id`, `evidence_path`, `status`)

PuppyGraph schema maps relational columns → graph labels/relationships.  
Core lineage still tracks the **jobs that refresh** these tables.

## Runtime sketch

1. Nightly (or hourly) DataKru jobs: normalize CRM/events/inventory → nodes/edges.
2. PuppyGraph connected to that store; motifs run as saved queries or batch materializations into `atlas_leads`.
3. Atlas API serves lead list + path payload; UI renders evidence graph snippet.
4. Sales feedback writes back → optional reweight job.

## Repo / deploy note (future)

- Keep Atlas docs under `roadmap/atlas/`.
- Implementation later: `app/` routes + optional `atlas/` service; PuppyGraph as Docker/K8s sidecar or managed instance—**not** required in Core prod until a pilot exists.
