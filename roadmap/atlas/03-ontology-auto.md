# Atlas — Auto ontology (car & bike)

**As of:** 2026-07-29  
**Pack id:** `auto-v0`

## Entities (starter)

| Entity | Examples / attributes |
|--------|------------------------|
| `Person` | id, phone/email hash, consent flags, last_seen |
| `Household` | id, geo, member links |
| `Vehicle` | vin/reg hash, make, model, segment, age, odometer |
| `Listing` | inventory id, model, price band, dealer_id |
| `Dealer` | id, brand, location, territory |
| `SearchSession` | person, models viewed, duration, channel |
| `AdClick` | campaign, creative, landing model |
| `ServiceVisit` | vehicle, workshop, date (replacement signal) |
| `LoanInquiry` | amount band, model interest |
| `GeoArea` | pincode / catchment |
| `Campaign` | channel, offer |

## Edges that create leads

| Edge | Meaning |
|------|---------|
| `Person -[:VIEWED]-> Listing` | Intent on model/price |
| `Person -[:OWNS]-> Vehicle` | Replacement / upgrade cycle |
| `Person -[:LIVES_IN]-> GeoArea` | Near dealer stock |
| `Person -[:INQUIRED]-> LoanInquiry` | Finance-ready segment |
| `Household -[:HAS_MEMBER]-> Person` | Second vehicle / family |
| `Listing -[:STOCKED_AT]-> Dealer` | Fulfilment path |
| `Person -[:CLICKED]-> AdClick` | Paid intent |
| `Vehicle -[:SERVICED_AT]-> ServiceVisit` | Ownership stage |

**Lead = a path, not a row.**

Example path:

`owns_5yr_city_bike` → `3× viewed_adventure_bike` → `within_15km_dealer_stock` → `no_open_deal`  
→ score + natural-language “why.”

## Intent motifs (v0 — ship 5–10)

1. **Replacement cycle** — owns vehicle age/km over threshold + recent model views.
2. **Stock match** — high view count on models in local dealer inventory.
3. **Finance-ready** — loan inquiry + matching listing views, no closed deal.
4. **Service → upgrade** — recent service on aging vehicle + premium segment views.
5. **Campaign retarget gap** — ad click + no CRM opportunity yet.
6. **Household expansion** — one vehicle in household + second-vehicle browsing.
7. **Price-band drift** — views moving upmarket over N sessions.
8. **Competitor browse** — (if data) viewed rival stock then your listing.

Each motif: Cypher/Gremlin template + score weights + explanation string template.

## Mapping wizard (product requirement)

For each source file/table, map columns → entity attributes / edge endpoints.  
Save as pack instance: `dealer_acme_auto_v0.yaml`.

## Privacy notes (auto)

- Prefer hashed phone/email; store consent + purpose on `Person`.
- No lead export without dealer-owned or consented first-party basis.
- Document retention in pilot SOW.
