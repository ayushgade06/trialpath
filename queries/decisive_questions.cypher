// Facts the patient hasn't given, ranked by how many undecided trials ask about them.
MATCH (t:Trial)-[:HAS_CRITERION]->(:Criterion)-[r:CONSTRAINS|EXCLUDES_STATE|REQUIRES_STATE|REQUIRES_BIOMARKER|EXCLUDES_BIOMARKER]->(x)
WHERE t.nct_id IN $tids AND r.confidence >= 0.8
  AND NOT EXISTS { (:Patient {id: $pid})-[:HAS_BIOMARKER|HAS_STATE]->(x) }
RETURN x.name AS concept, labels(x)[0] AS kind, count(DISTINCT t) AS decides, collect(DISTINCT t.nct_id)[0..5] AS examples
ORDER BY decides DESC, concept LIMIT 6
