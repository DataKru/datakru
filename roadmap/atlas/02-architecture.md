# Atlas — architecture

**As of:** 2026-11-24

## Stack

```text
Sources → DataKru pipelines (quality, jobs, lineage)
                ↓
     Clean node / edge tables (MySQL or DuckDB first)
                ↓
           PuppyGraph (openCypher over those tables)
                ↓
     Text-to-Cypher (schema-bound, read-only, one retry)
                ↓
      Atlas (question, path, why-sentence, export)
```

| Layer | Role | Owner |
|-------|------|--------|
| **1. Ingest & trust** | Upload, quality, jobs, OpenLineage | DataKru Core |
| **2. Ontology** | `auto-v0` objects and the column mapping | Atlas YAML |
| **3. Context graph** | Multi-hop paths | **PuppyGraph** |
| **4. Text-to-Cypher** | English question → openCypher, checked against the schema | Atlas API |
| **5. Screen** | Question box, path, why-sentence, CSV export | Atlas UI |

## Why PuppyGraph here (not for Core lineage)

| Fit | Why |
|-----|-----|
| Multi-hop lead finding | Person → sessions → models → inventory → dealer |
| Zero-ETL graph | Node/edge stay as tables DataKru already writes |
| Hide graph literacy | The user types English. Text-to-Cypher writes the query. The screen shows the path. |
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
2. PuppyGraph connected to that store. Three motif queries exist as known-good openCypher.
3. A question is turned into openCypher with only the `auto-v0` schema in the prompt. PuppyGraph runs it. The API returns the path and one sentence, or a rephrase message.
4. The screen renders that path. Sales feedback writes back later. It is not part of v1.

## Repo / deploy note (future)

- Keep Atlas docs under `roadmap/atlas/`.
- Implementation later: `app/` routes + optional `atlas/` service; PuppyGraph as Docker/K8s sidecar or managed instance—**not** required in Core prod until a pilot exists.
