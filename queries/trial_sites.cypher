// Open sites of one trial, nearest first (distance from the patient's city).
MATCH (t:Trial {nct_id: $nct_id})-[r:RECRUITS_AT]->(f:Facility)
WHERE r.status IN ['RECRUITING', 'NOT_YET_RECRUITING', 'UNKNOWN']
WITH f, r, CASE WHEN $lat IS NULL THEN null ELSE point.distance(f.location, point({latitude: $lat, longitude: $lon})) END AS d
RETURN f.name AS name, f.city AS city, f.country AS country, f.lat AS lat, f.lon AS lon, r.status AS status,
       CASE WHEN d IS NULL THEN null ELSE round(d / 1000) END AS km
ORDER BY km, name LIMIT 25
