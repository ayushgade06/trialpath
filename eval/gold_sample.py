"""Draw the extraction gold-set sample: criteria with what rules-v1 extracted, ready for labelling.

  uv run python -m eval.gold_sample   ->  eval/gold_candidates.jsonl (deterministic, seed 7)

Strata: 90 criteria with an exclusion-capable rule (confidence >= 0.8), 50 with only low-confidence rules,
60 with no rule but a keyword hinting at one of the 7 rule types (recall)."""
import json, pathlib, random, re
from pipeline.extract_rules import EXTRACTOR, extract
from trialpath.verdict import EXCLUDE_MIN_CONFIDENCE

ROOT = pathlib.Path(__file__).resolve().parents[1]
HINT = re.compile(r"\b(ecog|performance status|brain|cns|metasta|measurable|recist|prior|previous|line[s]? of|her2|"
                  r"hormone receptor|estrogen|egfr|alk|ros1|kras|pd-?l1|brca|pik3ca|esr1|early|advanced)\b", re.I)


def rule_dict(r) -> dict:
    return {"rule": r.rel, "target": r.key, "target_label": r.label, "params": r.props, "confidence": r.confidence, "match": r.match}


def main():
    crit = json.loads((ROOT / "build" / "normalized.json").read_text(encoding="utf-8"))["criteria"]
    rng = random.Random(7)
    rng.shuffle(crit)
    hi, lo, miss = [], [], []
    for c in crit:
        rules = extract(c["kind"], c["text"])
        row = {"id": c["id"], "section": c["kind"], "text": c["text"], "extracted": [rule_dict(r) for r in rules]}
        if any(r.confidence >= EXCLUDE_MIN_CONFIDENCE for r in rules):
            hi.append(row)
        elif rules:
            lo.append(row)
        elif HINT.search(c["text"]) and len(c["text"]) < 400:
            miss.append(row)
    sample = [dict(r, stratum="high_conf") for r in hi[:90]] + [dict(r, stratum="low_conf") for r in lo[:50]] + \
             [dict(r, stratum="no_rule") for r in miss[:60]]
    out = ROOT / "eval" / "gold_candidates.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in sample), encoding="utf-8")
    print(f"{EXTRACTOR}: wrote {len(sample)} candidates to {out.relative_to(ROOT)} "
          f"(pool: {len(hi)} high-conf, {len(lo)} low-conf, {len(miss)} hinted no-rule)")


if __name__ == "__main__":
    main()
