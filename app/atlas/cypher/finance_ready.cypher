// Motif: finance_ready
// Who asked about a loan and still has no closed deal?
MATCH (p:Person {consent: true})-[:INQUIRED]->(liq:LoanInquiry {status: 'open'})
MATCH (p)-[vw:VIEWED]->(l:Listing)
WHERE toLower(l.model) CONTAINS toLower(liq.model_interest)
   OR toLower(liq.model_interest) CONTAINS toLower(l.model)
RETURN p.id AS person_id,
       liq.id AS loan_inquiry_id,
       l.id AS listing_id,
       liq.status AS status,
       (vw.view_count * 15) AS score,
       p.id + ' -[:INQUIRED]-> ' + liq.id + ' -[:VIEWED]-> ' + l.id AS evidence_path
ORDER BY score DESC
LIMIT 25
