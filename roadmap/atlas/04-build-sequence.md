# Atlas — build sequence

**As of:** 2026-07-29

## Principle

Ship **one vertical + one hero UX** (lead board with explain-why).  
Defer full ontology workbench until a paid auto pilot proves the motif loop.

## Timeline

### Week 0–2 — Ontology + synthetic graph

- [ ] Freeze `auto-v0` entities/edges ([03-ontology-auto.md](03-ontology-auto.md)).
- [ ] Generate synthetic CSV: people, vehicles, listings, sessions, dealers.
- [ ] DataKru jobs (or scripts) load → `atlas_nodes` / `atlas_edges` tables.
- [ ] Doc: column → ontology mapping example.

### Week 2–4 — PuppyGraph + motifs

- [ ] Run PuppyGraph (Docker) against those tables.
- [ ] Implement 3 Cypher motifs → scored lead rows API.
- [ ] Materialize `atlas_leads` (batch OK for MVP).

### Week 4–6 — Lead UI

- [ ] Atlas lead board: rank, score, evidence path snippet, status (new / contacted / won / lost).
- [ ] Export CSV or webhook stub for CRM.
- [ ] Nightly refresh job in DataKru for edge tables.

### Pilot — 1–2 dealers

- [ ] Real CRM + site events and/or inventory (minimum viable sources).
- [ ] Map via wizard/YAML; run motifs; salesperson weekly use.
- [ ] Capture feedback → case note ([06-dealer-pilot-pitch.md](06-dealer-pilot-pitch.md)).

### After proof — Pack #2

- [ ] Real estate ontology pack ([05-real-estate-pack.md](05-real-estate-pack.md)).
- [ ] Same engine, new labels/motifs/UI copy.

## Definition of done (MVP)

- Demo works on synthetic data end-to-end.
- PuppyGraph not exposed to end users.
- One motif explanation readable by a non-engineer salesperson.
- Core DataKru prod trust gates **not** blocked by Atlas infra (sidecar only when piloting).

## Explicit non-goals for MVP

- Full Palantir-style ontology studio for arbitrary domains.
- Petabyte lakehouse story.
- Agent / text-to-Cypher as primary UX.
- Replacing Marquez lineage UI.
