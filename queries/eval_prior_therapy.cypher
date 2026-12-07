// Drug -> class closure: every path from a drug the patient received to a prior-therapy rule of a candidate trial.
MATCH path = (p:Patient {id: $pid})-[:RECEIVED]->(:Drug)-[:IN_CLASS|BROADER]->{0,4}(k)<-[r:EXCLUDES_PRIOR|REQUIRES_PRIOR]-(cr:Criterion)
WHERE cr.nct_id IN $tids
RETURN cr.nct_id AS nct_id, cr.id AS crit, type(r) AS rule, k.name AS target,
       [n IN nodes(path) | coalesce(n.name, n.id)] AS evidence
