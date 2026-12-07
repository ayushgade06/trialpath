"""Normalize cached CT.gov pages into flat entities: trials, conditions (MeSH + BROADER), facilities, interventions, criteria bullets.

Writes build/normalized.json and prints a stats table.
"""
import gzip, hashlib, json, pathlib, re
from pipeline import mesh

RAW = pathlib.Path("data/raw")
OUT = pathlib.Path("build/normalized.json")

_AGE = re.compile(r"([\d.]+)\s*(year|month|week|day)", re.I)
_UNIT = {"year": 1.0, "month": 1 / 12, "week": 1 / 52.1775, "day": 1 / 365.25}


def parse_age(s: str | None) -> float | None:
    """'18 Years' -> 18.0, '6 Months' -> 0.5. None/garbage -> None."""
    if not s:
        return None
    m = _AGE.search(s)
    return round(float(m.group(1)) * _UNIT[m.group(2).lower()], 3) if m else None


_HEAD = re.compile(r"^\s*(?:key\s+)?(inclusion|exclusion)s?\s*(?:criteria|criterion)?\b.*?:?\s*$", re.I)
_BULLET = re.compile(r"^\s*(?:[*\-•·▪◦o]|\d{1,2}[.)]|[a-z][.)]|\(\w{1,3}\))\s+")


def clean(s: str) -> str:
    if "â" in s or "Ã" in s:  # UTF-8 read as cp1252 upstream ("â‰¥" -> "≥")
        try:
            s = s.encode("cp1252").decode("utf-8")
        except UnicodeError:
            pass
    return re.sub(r"\\([<>=\[\]()*_~^#+.-])", r"\1", s).strip()


def split_criteria(text: str | None) -> list[dict]:
    """Split eligibility text into bullets with section (inclusion/exclusion). Non-bullet lines continue the previous bullet
    if they look like a continuation, else become their own bullet. Headings switch the section."""
    if not text:
        return []
    section, out = "inclusion", []
    for raw in text.replace("\r", "").split("\n"):
        line = raw.strip()
        if not line:
            continue
        is_bullet = bool(_BULLET.match(raw))
        # headings: "Exclusion Criteria:", and also "Cohort-specific inclusion criteria:" / "Part B Exclusion Criteria"
        heads = re.findall(r"\b(inclusion|exclusion)s?\s+criteri", line, re.I)
        h = _HEAD.match(line)
        if len(line) < 90 and (h and len(line) < 60 or heads and (not is_bullet or line.endswith(":"))):
            section = (heads[-1] if heads else h.group(1)).lower()
            continue
        body = clean(_BULLET.sub("", raw, count=1) if is_bullet else line)
        if not body:
            continue
        if not is_bullet and out and out[-1]["section"] == section and not body.endswith(":") and body[:1].islower():
            out[-1]["text"] += " " + body
        else:
            out.append({"section": section, "text": body})
    return out


def fkey(name: str, city: str, country: str) -> str:
    return hashlib.sha1(f"{name}|{city}|{country}".lower().encode()).hexdigest()[:16]


def slug(s: str) -> str:
    return "txt:" + re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def load_studies():
    seen = set()
    for p in sorted(RAW.glob("*/*.json.gz")):
        for s in json.loads(gzip.decompress(p.read_bytes())).get("studies", []):
            nct = s["protocolSection"]["identificationModule"]["nctId"]
            if nct not in seen:
                seen.add(nct)
                yield s


def normalize():
    trials, conditions, facilities, interventions = [], {}, {}, {}
    studies, recruits, criteria = [], [], []
    for s in load_studies():
        ps, ds = s["protocolSection"], s.get("derivedSection", {})
        nct = ps["identificationModule"]["nctId"]
        el = ps.get("eligibilityModule", {})
        phases = ps.get("designModule", {}).get("phases") or []
        trials.append({
            "nct_id": nct,
            "title": ps["identificationModule"].get("briefTitle", ""),
            "official_title": ps["identificationModule"].get("officialTitle", ""),
            "status": ps.get("statusModule", {}).get("overallStatus"),
            "phase": "/".join(p.replace("PHASE", "Phase ").replace("EARLY_Phase 1", "Early Phase 1") for p in phases if p != "NA") or "N/A",
            "min_age": parse_age(el.get("minimumAge")),
            "max_age": parse_age(el.get("maximumAge")),
            "sex": el.get("sex", "ALL"),
            "healthy_volunteers": bool(el.get("healthyVolunteers")),
            "last_update": ps.get("statusModule", {}).get("lastUpdatePostDateStruct", {}).get("date"),
            "url": f"https://clinicaltrials.gov/study/{nct}",
            "conditions_text": "; ".join(ps.get("conditionsModule", {}).get("conditions", [])),
        })
        cb = ds.get("conditionBrowseModule", {})
        meshes, ancs = cb.get("meshes", []), cb.get("ancestors", [])
        for m in meshes + ancs:
            conditions[m["id"]] = {"cid": m["id"], "name": m["term"], "mesh_id": m["id"]}
        for m in meshes:
            studies.append((nct, m["id"]))
        if not meshes:
            for c in ps.get("conditionsModule", {}).get("conditions", []):
                cid = slug(c)
                conditions[cid] = {"cid": cid, "name": c, "mesh_id": None}
                studies.append((nct, cid))
        for iv in ps.get("armsInterventionsModule", {}).get("interventions", []):
            iid = slug(iv["name"])[4:][:80]
            interventions[iid] = {"iid": iid, "name": iv["name"], "type": iv.get("type"),
                                  "other_names": iv.get("otherNames", [])}
            studies_iv = (nct, iid)
            recruits.append(("TESTS",) + studies_iv)
        for loc in ps.get("contactsLocationsModule", {}).get("locations", []):
            gp = loc.get("geoPoint")
            if not gp or not loc.get("facility"):
                continue
            k = fkey(loc["facility"], loc.get("city", ""), loc.get("country", ""))
            facilities[k] = {"key": k, "name": loc["facility"], "city": loc.get("city", ""),
                             "country": loc.get("country", ""), "lat": gp["lat"], "lon": gp["lon"]}
            recruits.append(("RECRUITS_AT", nct, k, loc.get("status") or "UNKNOWN"))
        counters = {"inclusion": 0, "exclusion": 0}
        for b in split_criteria(el.get("eligibilityCriteria")):
            counters[b["section"]] += 1
            criteria.append({"id": f"{nct}-{b['section'][0].upper()}{counters[b['section']]}", "nct_id": nct,
                             "kind": b["section"], "ordinal": counters[b["section"]], "text": b["text"]})
    # MeSH: true parent edges from NLM tree numbers (CT.gov's ancestor list mixes all of a study's terms)
    tree = mesh.fetch([c for c in conditions if not c.startswith("txt:")])
    for d, n in tree.items():
        conditions.setdefault(d, {"cid": d, "name": n["name"], "mesh_id": d})
    mesh_edges = mesh.parent_edges(tree)
    tests = [r[1:] for r in recruits if r[0] == "TESTS"]
    recruits = [r[1:] for r in recruits if r[0] == "RECRUITS_AT"]
    return {
        "trials": trials, "conditions": list(conditions.values()), "facilities": list(facilities.values()),
        "interventions": list(interventions.values()), "studies": sorted(set(studies)),
        "broader": sorted(mesh_edges), "recruits_at": sorted(set(recruits)), "tests": sorted(set(tests)),
        "criteria": criteria,
    }


def main():
    d = normalize()
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(d))
    n = len(d["trials"])
    crit_by = {}
    for c in d["criteria"]:
        crit_by.setdefault(c["nct_id"], set()).add(c["kind"])
    both = sum(1 for v in crit_by.values() if v == {"inclusion", "exclusion"})
    geo = len({r[0] for r in d["recruits_at"]})
    for k, v in d.items():
        print(f"{k:15} {len(v):>7}")
    print(f"trials with inclusion+exclusion bullets: {both}/{n} = {both/n:.1%}")
    print(f"trials with >=1 geolocated site:        {geo}/{n} = {geo/n:.1%}")


if __name__ == "__main__":
    main()
