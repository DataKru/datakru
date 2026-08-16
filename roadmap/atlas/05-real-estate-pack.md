# Atlas — Real estate pack (second vertical)

**As of:** 2026-07-29  
**Pack id:** `realestate-v0` (after auto pilot proof)

## Reuse

Same Atlas shell + PuppyGraph + DataKru refresh jobs.  
**Vertical = ontology + motifs + UI labels**, not a rewrite.

## Entities (starter)

| Entity | Notes |
|--------|--------|
| `Buyer` / `Person` | Consent, budget band, intent stage |
| `Property` | type, BHK, price, status |
| `Listing` | portal/broker listing |
| `Broker` / `Agency` | territory |
| `SiteVisit` | strong intent signal |
| `Loan` / `LoanInquiry` | finance-ready |
| `Neighborhood` / `GeoArea` | catchment, schools, commute proxies if licensed |
| `Campaign` | ads / WhatsApp blasts |

## Edges / motifs (examples)

- Buyer viewed listing cluster in neighborhood → local inventory match.
- Multiple site visits, no booking → hot lead + assigned broker.
- Loan inquiry + budget-aligned listings → finance-ready push.
- Price-band drift upward across sessions.
- Campaign click → no CRM opportunity yet.

## GTM note

Do not start RE sales until auto has: working demo, one pilot conversation, and clear data-minimum checklist. Same commercial sprint shape: map sources → pack → lead board in ~2 weeks.
