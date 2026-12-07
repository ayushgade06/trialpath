"""Score the extractor against the labelled gold set and write EXTRACTION.md.

  uv run python -m eval.gold_score

The labels (eval/gold_criteria.jsonl) judge the rules rules-v1 produced when the sample was drawn
(eval/gold_candidates.jsonl). The current extractor is re-run on the same sentences: a rule identical to a labelled
v1 rule inherits its label; a rule v1 did not produce is counted as unlabelled. Precision is split by what a rule can
do: confidence >= 0.8 can mark a trial EXCLUDED, lower confidence can only turn a criterion into a question."""
import collections, json, pathlib
from pipeline.extract_rules import EXTRACTOR, extract
from trialpath.verdict import EXCLUDE_MIN_CONFIDENCE

ROOT = pathlib.Path(__file__).resolve().parents[1]
MEASURED = "rules-v1"
load = lambda p: [json.loads(l) for l in (ROOT / p).read_text(encoding="utf-8").splitlines() if l.strip()]
key = lambda r: (r["rule"], r["target"], json.dumps(r["params"], sort_keys=True))


def tally(rows):
    """rows: (rule_dict, label_or_None). Returns tiers, by-type for exclusion-capable, errors, wrong list, unlabelled."""
    tiers = {"hi": [0, 0], "lo": [0, 0]}
    by_type = collections.defaultdict(lambda: [0, 0])
    errors, wrong, unlabelled = collections.Counter(), [], 0
    for r, v, crit in rows:
        if v is None:
            unlabelled += r["confidence"] >= EXCLUDE_MIN_CONFIDENCE
            continue
        ok, hi = v["verdict"] == "correct", r["confidence"] >= EXCLUDE_MIN_CONFIDENCE
        t = tiers["hi" if hi else "lo"]
        t[0] += ok; t[1] += 1
        if hi:
            by_type[r["rule"]][0] += ok; by_type[r["rule"]][1] += 1
            if not ok:
                errors[v.get("error_type") or "other"] += 1
                wrong.append((crit, r["rule"], r["target"], v.get("reason")))
    return tiers, by_type, errors, wrong, unlabelled


def score() -> dict:
    cands, labels = load("eval/gold_candidates.jsonl"), load("eval/gold_criteria.jsonl")
    assert [c["id"] for c in cands] == [l["id"] for l in labels], "labels out of sync with candidates"
    v1, now, missed = [], [], collections.Counter()
    for c, l in zip(cands, labels):
        assert len(c["extracted"]) == len(l["rules"]), c["id"]
        # a rule the labeller listed as missed counts as correct when a later extractor produces it
        lab = {key(m): {"verdict": "correct"} for m in l["missed"]} | {key(r): v for r, v in zip(c["extracted"], l["rules"])}
        v1 += [(r, v, c["id"]) for r, v in zip(c["extracted"], l["rules"])]
        for r in extract(c["section"], c["text"]):
            d = {"rule": r.rel, "target": r.key, "params": r.props, "confidence": r.confidence}
            now.append((d, lab.get(key(d)), c["id"]))
        for m in l["missed"]:
            missed[m["rule"]] += 1
    found = sum(1 for _, v, _ in v1 if v["verdict"] == "correct")
    return {"v1": tally(v1), "now": tally(now), "missed": missed, "n": len(cands),
            "recall_est": found / (found + sum(missed.values())) if found else 0.0}


pct = lambda a, b: f"{a / b:.0%} ({a}/{b})" if b else "n/a"


def main():
    s = score()
    (t1, bt1, err1, wrong1, _), (t2, bt2, _, wrong2, unl2) = s["v1"], s["now"]
    types = sorted(set(bt1) | set(bt2))
    lines = [
        "# Extraction quality", "",
        f"Measured on a {s['n']}-criterion gold set drawn by `eval/gold_sample.py` (seed 7, stratified: 90 criteria with an",
        "exclusion-capable rule, 50 with only low-confidence rules, 60 with no rule but a keyword hinting at one).",
        "",
        "> **Labels are AI-assisted and pending human review.** A Claude subagent labelled `eval/gold_criteria.jsonl`",
        "> against a written rubric (a rule must apply to all participants, with the right polarity, target and threshold).",
        "> No clinician or trained annotator has signed them off yet. Treat the numbers as indicative.",
        "",
        f"`{MEASURED}` is what was labelled. `{EXTRACTOR}` is the current extractor, re-run on the same sentences: its fixes",
        "were designed after reading the v1 errors, so its column is optimistic (it is scored on the data that shaped it).",
        "",
        "## Precision", "",
        f"| Rule tier | What it can do | `{MEASURED}` | `{EXTRACTOR}` (same sample) |", "|---|---|---|---|",
        f"| Exclusion-capable (confidence ≥ 0.8) | mark a trial EXCLUDED | {pct(*t1['hi'])} | {pct(*t2['hi'])} |",
        f"| Question-only (confidence < 0.8) | turn a criterion into a question | {pct(*t1['lo'])} | {pct(*t2['lo'])} |",
        "", f"`{EXTRACTOR}` produced {unl2} exclusion-capable rule(s) on this sample that v1 did not, so they have no label.",
        "", "### Exclusion-capable rules by type", "", f"| Rule | `{MEASURED}` | `{EXTRACTOR}` |", "|---|---|---|",
        *[f"| `{k}` | {pct(*bt1.get(k, [0, 0]))} | {pct(*bt2.get(k, [0, 0]))} |" for k in types],
        "", f"### Error types among wrong exclusion-capable `{MEASURED}` rules", "",
        *[f"- {k}: {v}" for k, v in err1.most_common()],
        "", "## Recall (estimate)", "",
        f"Correct `{MEASURED}` rules ÷ (correct rules + rules the labeller says were missed) = **{s['recall_est']:.0%}**.",
        "Missed rules by type: " + (", ".join(f"`{k}` {v}" for k, v in s["missed"].most_common()) or "none") + ".",
        "This overstates true recall: the sample only covers sentences the extractor or a keyword filter touched.",
        "", f"## Exclusion-capable rules still wrong in `{EXTRACTOR}`", "",
        "| Criterion | Rule | Target | Why wrong |", "|---|---|---|---|",
        *[f"| {i} | `{r}` | {t} | {(why or '').replace('|', '/')} |" for i, r, t, why in wrong2],
        "", f"Fixed since `{MEASURED}` (each with a regression case in `tests/test_extract.py`): `HR - positive` read as",
        "negative; negation anywhere in a sentence flipping a driver-gene list; bullets ending in \"or\" (one alternative of a",
        "list) and drugs given as examples (\"including…\") are now question-only.",
        "", "Regenerate: `make gold`.", ""]
    (ROOT / "EXTRACTION.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"{MEASURED} exclusion-capable precision {pct(*t1['hi'])}; {EXTRACTOR} {pct(*t2['hi'])} (+{unl2} unlabelled); "
          f"recall est {s['recall_est']:.0%}")


if __name__ == "__main__":
    main()
