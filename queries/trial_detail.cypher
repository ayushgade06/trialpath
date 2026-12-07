// One trial: header, all criteria (structured or not), tested drugs with classes.
MATCH (t:Trial {nct_id: $nct_id})
CALL (t) { MATCH (t)-[:HAS_CRITERION]->(cr:Criterion)
           RETURN collect({id: cr.id, section: cr.kind, ordinal: cr.ordinal, text: cr.text, structured: cr.structured}) AS criteria }
CALL (t) { OPTIONAL MATCH (t)-[:TESTS]->(i:Intervention)
           OPTIONAL MATCH (i)-[:SAME_AS]->(d:Drug)-[:IN_CLASS]->(k:DrugClass)
           RETURN collect(DISTINCT {name: i.name, type: i.type, drug: d.name, class: k.name}) AS interventions }
CALL (t) { MATCH (t)-[:STUDIES]->(c:Condition) RETURN collect(c.name) AS conditions }
RETURN t.nct_id AS nct_id, t.title AS title, t.official_title AS official_title, t.phase AS phase, t.status AS status,
       t.min_age AS min_age, t.max_age AS max_age, t.sex AS sex, t.url AS url, t.last_update AS last_update,
       conditions, criteria, interventions
