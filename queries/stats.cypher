CALL () { MATCH (t:Trial) RETURN count(t) AS trials }
CALL () { MATCH (f:Facility) RETURN count(f) AS facilities }
CALL () { MATCH (c:Criterion) RETURN count(c) AS criteria, sum(CASE WHEN c.structured THEN 1 ELSE 0 END) AS structured }
CALL () { MATCH (c:Condition) RETURN count(c) AS conditions }
CALL () { MATCH (d:Drug) RETURN count(d) AS drugs }
RETURN trials, facilities, criteria, structured, conditions, drugs
