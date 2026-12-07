// Post-import enrichment: lat/lon floats -> POINT (import columns are plain floats).
MATCH (f:Facility) WHERE f.lat IS NOT NULL
SET f.location = point({latitude: f.lat, longitude: f.lon});
