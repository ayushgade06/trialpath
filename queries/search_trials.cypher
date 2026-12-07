// Full-text (BM25) search over trial titles and condition text. Relate needs a MATCH before SEARCH.
MATCH (t:Trial)
SEARCH t IN (FULLTEXT INDEX trial_text FOR $query LIMIT $limit) SCORE AS score
RETURN t.nct_id AS nct_id, t.title AS title, t.phase AS phase, t.status AS status, score
ORDER BY score DESC
