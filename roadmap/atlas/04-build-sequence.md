# Atlas — build sequence

**Locked:** 2026-11-24  
**Status:** Locked for build. No Atlas code yet.

## Principle

v1 is one screen: a question in English, an answer that is a path.

Text-to-Cypher is the interface. The three auto motifs are starter questions, so the box is never empty. They are not the product. A board of saved queries with no question box is not a v1.

PuppyGraph is in v1. It is the engine that runs the generated openCypher and rejects labels that are not in the schema.

## Rules for the question box

- The prompt contains only `auto-v0` labels and edges. The model does not invent the ontology.
- Generated queries are read-only.
- PuppyGraph rejects an unknown label. On failure, one retry with the error text, then ask the user to rephrase.
- No path, no answer. The screen shows the people and the edges that got there, plus one sentence.
- Log the question, the Cypher, and pass or fail.

## Timeline

### Week 1 — Tables

- [x] Freeze `auto-v0` entities and edges (`config/atlas/auto_v0.yaml`, [03-ontology-auto.md](03-ontology-auto.md)).
- [x] Generate synthetic CSV: people, vehicles, listings, sessions, dealers (`app/atlas/synthetic.py`).
- [x] DataKru job `atlas_refresh` loads typed tables plus `atlas_nodes` / `atlas_edges` into DuckDB.
- [x] That job emits OpenLineage. Marquez stays the lineage view.

### Week 2 — Cypher that already works

- [ ] Run PuppyGraph in Docker against those tables. Schema sketch: `app/atlas/puppygraph-schema.example.json`.
- [x] Hand-write the three motif queries in openCypher (`app/atlas/cypher/`).
- [x] Each query returns an evidence path (DuckDB SQL runner ships now; PuppyGraph executes the Cypher twins next).
- [x] These three queries are the bar the model has to match.

### Week 3 — Text-to-Cypher

- [x] Starter chips → motif leads via `/api/atlas/ask` (`app/atlas/text2cypher.py`).
- [x] Free-text path: schema validation + one retry; LLM optional via `ATLAS_LLM_API_KEY` / `OPENAI_API_KEY`.
- [ ] PuppyGraph executes validated free-text Cypher (starters already return paths without it).
- [ ] Done when each starter question succeeds 4 times out of 5 on the synthetic graph.

### Week 4 — The screen

- [ ] Question box, path, why-sentence, lead rows, status, CSV export.
- [ ] PuppyGraph’s own console is not linked from the product.
- [ ] Demo is upload → refresh job → ask a question → read the path. Synthetic data only.

### Pilot — one dealer

- [ ] Their CRM and inventory as files. A row with no consent flag is dropped.
- [ ] A salesperson asks their own question and can read the path.
- [ ] One written note ([06-dealer-pilot-pitch.md](06-dealer-pilot-pitch.md)).

### After that note — Pack #2

- [ ] Real estate ontology ([05-real-estate-pack.md](05-real-estate-pack.md)).
- [ ] Same question box, new labels.

## Definition of done (v1)

- A person who does not know Cypher asks one of the three starter questions and gets a path they can read.
- The same person can ask a fourth question in their own words, and a failed query does not invent an answer.
- PuppyGraph is not exposed in the UI.
- Core DataKru production is unchanged. Atlas is a sidecar.

## Explicit non-goals for v1

- Ontology studio for arbitrary domains.
- Petabyte lakehouse story.
- A Cypher editor for the end user.
- Writes, deletes, or CRM updates from generated queries.
- Replacing the Marquez lineage UI.
- Text-to-Cypher over Core lineage. Atlas questions hit the context graph only.
