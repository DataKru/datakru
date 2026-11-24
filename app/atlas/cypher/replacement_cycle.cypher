// Motif: replacement_cycle
// Who owns an aging bike and recently looked at a newer model?
MATCH (p:Person {consent: true})-[:OWNS]->(v:Vehicle)
WHERE v.age_years >= 5
MATCH (p)-[vw:VIEWED]->(l:Listing)
WHERE vw.view_count >= 2 AND l.segment <> v.segment
RETURN p.id AS person_id,
       v.id AS vehicle_id,
       l.id AS listing_id,
       vw.view_count AS view_count,
       (v.age_years * 10 + vw.view_count) AS score,
       p.id + ' -[:OWNS]-> ' + v.id + ' -[:VIEWED]-> ' + l.id AS evidence_path
ORDER BY score DESC
LIMIT 25
