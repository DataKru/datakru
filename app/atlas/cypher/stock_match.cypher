// Motif: stock_match
// Who keeps viewing a model we have in stock nearby?
MATCH (p:Person {consent: true})-[vw:VIEWED]->(l:Listing)-[:STOCKED_AT]->(d:Dealer)
WHERE vw.view_count >= 3 AND d.geo_id = p.geo_id
MATCH (p)-[:LIVES_IN]->(g:GeoArea)
RETURN p.id AS person_id,
       l.id AS listing_id,
       d.id AS dealer_id,
       vw.view_count AS view_count,
       (vw.view_count * 12) AS score,
       p.id + ' -[:VIEWED]-> ' + l.id + ' -[:STOCKED_AT]-> ' + d.id AS evidence_path
ORDER BY score DESC
LIMIT 25
