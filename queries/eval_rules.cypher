// Every structured rule of the candidate trials, with the patient's matching fact (if any).
MATCH (t:Trial)-[:HAS_CRITERION]->(cr:Criterion)-[r:EXCLUDES_PRIOR|REQUIRES_PRIOR|REQUIRES_BIOMARKER|EXCLUDES_BIOMARKER|CONSTRAINS|EXCLUDES_STATE|REQUIRES_STATE]->(x)
WHERE t.nct_id IN $tids
OPTIONAL MATCH (:Patient {id: $pid})-[fact:HAS_BIOMARKER|HAS_STATE]->(x)
RETURN t.nct_id AS nct_id, cr.id AS crit, cr.kind AS section, cr.text AS text, type(r) AS rule, properties(r) AS params,
       x.name AS target, properties(fact) AS fact
ORDER BY nct_id, crit
