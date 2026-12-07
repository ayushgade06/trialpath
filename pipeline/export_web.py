"""Export the committed .rl into the web payload (generated from the store, so the two never drift):
  web/public/data/graph.json.gz      nodes + relationships the matcher needs (structured criteria only)
  web/public/data/eligibility.json.gz  {nct_id: [[section, ordinal, text, structured], ...]} for the trial drawer
  web/public/data/meta.json          snapshot date, counts, lookup vocabularies (conditions, drugs, cities)
"""
import gzip, json, pathlib
from trialpath.store import Store, manifest, ROOT

OUT = ROOT / "web" / "public" / "data"
NODES = {  # label -> (key, properties exported)
    "Trial": ("nct_id", ["nct_id", "title", "phase", "status", "min_age", "max_age", "sex", "url", "last_update"]),
    "Condition": ("cid", ["cid", "name", "mesh_id"]),
    "Facility": ("key", ["key", "name", "city", "country", "lat", "lon"]),
    "Intervention": ("iid", ["iid", "name", "type"]),
    "Drug": ("name", ["name", "synonyms"]),
    "DrugClass": ("name", ["name"]),
    "Biomarker": ("name", ["name"]),
    "Concept": ("name", ["name", "value_type"]),
    "Criterion": ("id", ["id", "nct_id", "kind", "ordinal", "text", "structured", "confidence"]),
}
RULES = ["EXCLUDES_PRIOR", "REQUIRES_PRIOR", "REQUIRES_BIOMARKER", "EXCLUDES_BIOMARKER", "CONSTRAINS", "EXCLUDES_STATE", "REQUIRES_STATE"]


def main():
    s = Store()
    key = {l: k for l, (k, _) in NODES.items()}
    payload = {"nodes": {}, "rels": []}
    for label, (k, props) in NODES.items():
        where = (" WHERE n.structured" if label == "Criterion" else
                 " WHERE EXISTS { (n)<-[x:RECRUITS_AT]-() WHERE x.status IN ['RECRUITING', 'NOT_YET_RECRUITING', 'UNKNOWN'] }" if label == "Facility" else "")
        rows = s.cypher(f"MATCH (n:{label}){where} RETURN " + ", ".join(f"n.{p} AS {p}" for p in props) + f" ORDER BY n.{k}")
        payload["nodes"][label] = [{p: v for p, v in r.items() if v is not None} for r in rows]
    pairs = [("STUDIES", "Trial", "Condition"), ("BROADER", "Condition", "Condition"), ("BROADER", "DrugClass", "DrugClass"),
             ("IN_CLASS", "Drug", "DrugClass"), ("RECRUITS_AT", "Trial", "Facility"), ("TESTS", "Trial", "Intervention"),
             ("SAME_AS", "Intervention", "Drug"), ("HAS_CRITERION", "Trial", "Criterion")]
    pairs += [(t, "Criterion", end) for t in RULES for end in ("Drug", "DrugClass", "Biomarker", "Concept")]
    for typ, a, b in pairs:
        where = (" WHERE b.structured" if b == "Criterion" else
                 " WHERE x.status IN ['RECRUITING', 'NOT_YET_RECRUITING', 'UNKNOWN']" if typ == "RECRUITS_AT" else "")
        rows = s.cypher(f"MATCH (a:{a})-[x:{typ}]->(b:{b}){where} RETURN a.{key[a]} AS s, b.{key[b]} AS e, properties(x) AS p ORDER BY s, e")
        if rows:
            payload["rels"].append({"type": typ, "start": a, "skey": key[a], "end": b, "ekey": key[b],
                                    "rows": [{"s": r["s"], "e": r["e"], "p": {k: v for k, v in (r["p"] or {}).items() if v is not None}} for r in rows]})
    elig = {}
    for r in s.cypher("MATCH (c:Criterion) RETURN c.nct_id AS n, c.kind AS k, c.ordinal AS o, c.text AS t, c.structured AS st ORDER BY n, k DESC, o"):
        elig.setdefault(r["n"], []).append([r["k"][0], r["o"], r["t"], 1 if r["st"] else 0])
    lookups = s.run("lookups")[0]
    m = manifest()
    meta = {"snapshot_date": m.get("snapshot_date"), "relate_version": m.get("relate_version"), "store": m.get("store"),
            "conditions": sorted([c for c in lookups["conditions"] if c["trials"] > 0], key=lambda c: -c["trials"]),
            "drugs": sorted(lookups["drugs"], key=lambda d: d["name"]), "biomarkers": lookups["biomarkers"],
            "cities": json.loads((ROOT / "trialpath" / "cities.json").read_text(encoding="utf-8"))}
    OUT.mkdir(parents=True, exist_ok=True)
    for name, obj in [("graph.json.gz", payload), ("eligibility.json.gz", elig)]:
        (OUT / name).write_bytes(gzip.compress(json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode(), 9, mtime=0))
    (OUT / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    n = sum(len(v) for v in payload["nodes"].values())
    e = sum(len(r["rows"]) for r in payload["rels"])
    print(f"nodes {n}  rels {e}  " + "  ".join(f"{p.name} {p.stat().st_size/1e6:.2f} MB" for p in OUT.iterdir()))


if __name__ == "__main__":
    main()
