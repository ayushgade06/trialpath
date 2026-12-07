// Create the runtime-only Patient subgraph from a profile. Never committed: Python rolls it back, WASM deletes it.
CREATE (p:Patient {id: $pid, age: $age, sex: $sex, max_km: $max_km,
                   location: CASE WHEN $lat IS NULL THEN null ELSE point({latitude: $lat, longitude: $lon}) END})
WITH p
CALL (p) { UNWIND $conditions AS cid MATCH (c:Condition {cid: cid}) CREATE (p)-[:HAS_CONDITION]->(c) }
CALL (p) { UNWIND $drugs AS d MATCH (x:Drug {name: d}) CREATE (p)-[:RECEIVED]->(x) }
CALL (p) { UNWIND $biomarkers AS b MATCH (x:Biomarker {name: b.name}) CREATE (p)-[:HAS_BIOMARKER {status: b.status, value: b.value}]->(x) }
CALL (p) { UNWIND $states AS s MATCH (x:Concept {name: s.name}) CREATE (p)-[:HAS_STATE {value: s.value}]->(x) }
RETURN p.id AS id
