"""normalized.json + rule extraction -> build/csv/*.csv -> `relate import` -> schema + enrich -> data/trialpath.rl"""
import csv, json, pathlib, shutil, subprocess, sys
from pipeline.extract_rules import CONCEPTS, EXTRACTOR, extract, lexicon, therapy_hits

CSV = pathlib.Path("build/csv")
STORE = pathlib.Path("data/trialpath.rl")
RELATE = shutil.which("relate") or str(pathlib.Path("bin/relate-windows-amd64.exe" if sys.platform == "win32" else "bin/relate"))


def write(name: str, header: list[str], rows) -> str:
    path = CSV / f"{name}.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        n = 0
        for r in rows:
            w.writerow(["" if v is None else ("true" if v is True else "false" if v is False else v) for v in r])
            n += 1
    print(f"  {name:28} {n:>7}")
    return str(path)


def build_csv() -> tuple[list[str], dict]:
    d = json.load(open("build/normalized.json", encoding="utf-8"))
    drugs, classes, _, _ = lexicon()
    bios = [r["name"] for r in csv.DictReader(open("pipeline/lexicon/biomarkers.csv", encoding="utf-8"))]
    CSV.mkdir(parents=True, exist_ok=True)
    args, stats = [], {}

    def nodes(label, name, header, rows):
        args.extend(["--nodes", f"{label}={write(name, header, rows)}"])

    def rels(typ, name, header, rows):
        args.extend(["--relationships", f"{typ}={write(name, header, rows)}"])

    nodes("Trial", "trials", ["nct_id:ID(Trial)", "title", "official_title", "status", "phase", "min_age:float", "max_age:float",
                              "sex", "healthy_volunteers:boolean", "last_update", "url", "conditions_text"],
          ([t[k] for k in ["nct_id", "title", "official_title", "status", "phase", "min_age", "max_age", "sex",
                           "healthy_volunteers", "last_update", "url", "conditions_text"]] for t in d["trials"]))
    nodes("Condition", "conditions", ["cid:ID(Condition)", "name", "mesh_id"], ([c["cid"], c["name"], c["mesh_id"]] for c in d["conditions"]))
    nodes("Facility", "facilities", ["key:ID(Facility)", "name", "city", "country", "lat:float", "lon:float"],
          ([f[k] for k in ["key", "name", "city", "country", "lat", "lon"]] for f in d["facilities"]))
    nodes("Intervention", "interventions", ["iid:ID(Intervention)", "name", "type"], ([i["iid"], i["name"], i["type"]] for i in d["interventions"]))
    nodes("Drug", "drugs", ["name:ID(Drug)", "synonyms:string[]"], ([n, ";".join(filter(None, r["synonyms"].split("|")))] for n, r in drugs.items()))
    nodes("DrugClass", "drug_classes", ["name:ID(DrugClass)", "source"], ([k, "seed-v1"] for k in sorted(classes)))
    nodes("Biomarker", "biomarkers", ["name:ID(Biomarker)"], ([b] for b in bios))
    nodes("Concept", "concepts", ["name:ID(Concept)", "value_type"], ([k, v] for k, v in CONCEPTS.items()))

    # criteria + rule edges
    crit_rows, edges = [], {}
    for c in d["criteria"]:
        rules = extract(c["kind"], c["text"])
        crit_rows.append([c["id"], c["nct_id"], c["kind"], c["ordinal"], c["text"], bool(rules), EXTRACTOR if rules else None,
                          max((r.confidence for r in rules), default=None), ";".join(sorted({r.kind for r in rules})) or None])
        for r in rules:
            edges.setdefault((r.rel, r.label), []).append([c["id"], r.key, r.confidence, r.match, r.props.get("status"),
                                                           r.props.get("threshold"), r.props.get("min"), r.props.get("max"),
                                                           r.props.get("value"), r.props.get("any_of")])
    nodes("Criterion", "criteria", ["id:ID(Criterion)", "nct_id", "kind", "ordinal:int", "text", "structured:boolean", "extractor",
                                    "confidence:float", "rule_types"], crit_rows)
    rel_header = ["confidence:float", "match", "status", "threshold:int", "min:int", "max:int", "value", "any_of:boolean"]
    for (typ, label), rows in sorted(edges.items()):
        rels(typ, f"{typ.lower()}_{label.lower()}", [":START_ID(Criterion)", f":END_ID({label})"] + rel_header, rows)
        stats[f"{typ}->{label}"] = len(rows)

    rels("STUDIES", "studies", [":START_ID(Trial)", ":END_ID(Condition)"], d["studies"])
    rels("BROADER", "broader_condition", [":START_ID(Condition)", ":END_ID(Condition)"], d["broader"])
    rels("HAS_CRITERION", "has_criterion", [":START_ID(Trial)", ":END_ID(Criterion)"], ([c["nct_id"], c["id"]] for c in d["criteria"]))
    rels("RECRUITS_AT", "recruits_at", [":START_ID(Trial)", ":END_ID(Facility)", "status"], d["recruits_at"])
    rels("TESTS", "tests", [":START_ID(Trial)", ":END_ID(Intervention)"], d["tests"])
    same_as = {(i["iid"], key) for i in d["interventions"]
               for label, key, _ in therapy_hits(" ; ".join([i["name"], *i["other_names"]])) if label == "Drug"}
    rels("SAME_AS", "same_as", [":START_ID(Intervention)", ":END_ID(Drug)"], sorted(same_as))
    rels("IN_CLASS", "in_class", [":START_ID(Drug)", ":END_ID(DrugClass)"],
         ([n, k] for n, r in drugs.items() for k in r["classes"].split(";")))
    class_broader = [(r["name"], r["broader"]) for r in csv.DictReader(open("pipeline/lexicon/drug_classes.csv", encoding="utf-8")) if r["broader"]]
    rels("BROADER", "broader_class", [":START_ID(DrugClass)", ":END_ID(DrugClass)"], class_broader)
    stats.update(trials=len(d["trials"]), facilities=len(d["facilities"]), criteria=len(crit_rows),
                 structured_criteria=sum(1 for r in crit_rows if r[5]))
    return args, stats


def relate(*a, stdin: str | None = None) -> str:
    r = subprocess.run([RELATE, *a], input=stdin, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        sys.exit(f"relate {' '.join(a[:2])} failed ({r.returncode}):\n{r.stdout}\n{r.stderr}")
    return r.stdout


def main():
    args, stats = build_csv()
    if STORE.exists():
        shutil.rmtree(STORE) if STORE.is_dir() else STORE.unlink()
    print(relate("import", "--database", str(STORE), *args)[:2000])
    for f in ["schema", "enrich"]:
        relate("query", "--database", str(STORE), stdin=pathlib.Path(f"queries/{f}.cypher").read_text(encoding="utf-8"))
    m = json.loads(pathlib.Path("data/MANIFEST.json").read_text())
    m["store"] = stats
    m["relate_version"] = "1.5.0"
    pathlib.Path("data/MANIFEST.json").write_text(json.dumps(m, indent=2))
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
