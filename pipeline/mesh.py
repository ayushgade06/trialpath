"""MeSH hierarchy from NLM's SPARQL endpoint (id.nlm.nih.gov), cached to data/raw/mesh/tree.json.gz.

Returns {descriptor_id: {"name": str, "trees": [tree numbers]}} for the given ids and every tree ancestor.
A descriptor's parents are the descriptors owning each tree number minus its last segment.
"""
import gzip, json, pathlib, time
import httpx

CACHE = pathlib.Path("data/raw/mesh/tree.json.gz")
SPARQL = "https://id.nlm.nih.gov/mesh/sparql"
Q = """PREFIX meshv: <http://id.nlm.nih.gov/mesh/vocab#> PREFIX mesh: <http://id.nlm.nih.gov/mesh/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT DISTINCT ?ad ?al ?atn WHERE { VALUES ?d { %s } ?d meshv:treeNumber ?t . ?t meshv:parentTreeNumber* ?at .
  ?at rdfs:label ?atn . ?ad meshv:treeNumber ?at . ?ad rdfs:label ?al }"""


def fetch(ids: list[str]) -> dict:
    cached = json.loads(gzip.decompress(CACHE.read_bytes())) if CACHE.exists() else {"queried": [], "nodes": {}}
    todo = sorted(set(ids) - set(cached["queried"]))
    if todo:
        with httpx.Client(headers={"User-Agent": "trialpath/0.1"}, timeout=120) as c:
            for i in range(0, len(todo), 60):
                batch = todo[i:i + 60]
                r = c.get(SPARQL, params={"query": Q % " ".join(f"mesh:{d}" for d in batch), "format": "JSON", "limit": 10000})
                r.raise_for_status()
                for b in r.json()["results"]["bindings"]:
                    d = b["ad"]["value"].rsplit("/", 1)[1]
                    n = cached["nodes"].setdefault(d, {"name": b["al"]["value"], "trees": []})
                    if b["atn"]["value"] not in n["trees"]:
                        n["trees"].append(b["atn"]["value"])
                cached["queried"] += batch
                time.sleep(0.4)
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_bytes(gzip.compress(json.dumps(cached, sort_keys=True).encode(), mtime=0))
    return cached["nodes"]


def parent_edges(nodes: dict, branch: str = "C04") -> set[tuple[str, str]]:
    """Parent edges inside one MeSH branch (C04 = Neoplasms), so 'Breast Neoplasms' rolls up to 'Neoplasms'
    but not to 'Breast Diseases' (which would pull in non-cancer trials)."""
    owner = {t: d for d, n in nodes.items() for t in n["trees"]}
    return {(d, owner[t.rsplit(".", 1)[0]]) for d, n in nodes.items() for t in n["trees"]
            if t.startswith(branch + ".") and t.rsplit(".", 1)[0] in owner}
