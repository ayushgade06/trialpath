// Trials that study the patient's condition or any MeSH ancestor of it, fit age/sex, with the distance to the nearest site that is open (or of unknown status).
MATCH (p:Patient {id: $pid})-[:HAS_CONDITION]->(:Condition)-[:BROADER]->{0,8}(c:Condition)<-[:STUDIES]-(t:Trial)
WHERE t.status IN $statuses
  AND coalesce(t.min_age, 0) <= p.age AND coalesce(t.max_age, 200) >= p.age
  AND (t.sex = 'ALL' OR t.sex = p.sex)
WITH DISTINCT p, t, collect(DISTINCT c.name) AS via
OPTIONAL MATCH (t)-[rs:RECRUITS_AT]->(f:Facility) WHERE rs.status IN ['RECRUITING', 'NOT_YET_RECRUITING', 'UNKNOWN']
WITH p, t, via, min(point.distance(f.location, p.location)) AS dmin
RETURN t.nct_id AS nct_id, t.title AS title, t.phase AS phase, t.status AS status, via,
       CASE WHEN dmin IS NULL THEN null ELSE round(dmin / 1000) END AS km
