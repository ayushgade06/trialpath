// Vocabulary for profile forms: conditions with trial counts, drugs, biomarkers.
CALL () { MATCH (c:Condition) WHERE c.mesh_id IS NOT NULL
          RETURN collect({cid: c.cid, name: c.name, trials: COUNT { (c)<-[:STUDIES]-() }}) AS conditions }
CALL () { MATCH (d:Drug) OPTIONAL MATCH (d)-[:IN_CLASS]->(k) RETURN collect({name: d.name, synonyms: d.synonyms, class: k.name}) AS drugs }
CALL () { MATCH (b:Biomarker) RETURN collect(b.name) AS biomarkers }
RETURN conditions, drugs, biomarkers
