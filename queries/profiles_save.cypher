// Saved profiles live in the browser's OPFS Relate store only (never uploaded).
MERGE (s:SavedProfile {id: $id}) SET s.name = $name, s.json = $json, s.saved_at = $saved_at RETURN s.id AS id
