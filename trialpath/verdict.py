"""Three-valued criterion logic and trial verdicts. Mirrored 1:1 in web/src/verdict.ts; both run tests/vectors/verdict_cases.json.

A rule row = {rule, params, target, fact, path}. `path` is the evidence path (list) for prior-therapy rules, or None.
"""
SAT, VIOL, UNK = "SATISFIED", "VIOLATED", "UNKNOWN"
EXCLUDE_MIN_CONFIDENCE = 0.8


def status_match(required: str, actual: str, target: str) -> bool:
    # HER2-low (IHC 1+/2+, ISH-) is clinically a subset of HER2-negative
    return required == actual or (target == "HER2" and required == "negative" and actual == "low")


def rule_outcome(row: dict) -> str:
    rule, p, fact = row["rule"], row["params"] or {}, row.get("fact")
    if rule == "EXCLUDES_PRIOR":
        return VIOL if row.get("path") else SAT
    if rule == "REQUIRES_PRIOR":
        return SAT if row.get("path") else VIOL
    if fact is None:
        return UNK
    if rule == "REQUIRES_BIOMARKER":
        if p.get("threshold") is not None:
            if fact.get("status") == "negative":
                return VIOL
            if fact.get("value") is None:
                return UNK
            return SAT if fact["value"] >= p["threshold"] else VIOL
        return SAT if status_match(p["status"], fact.get("status"), row["target"]) else VIOL
    if rule == "EXCLUDES_BIOMARKER":
        return VIOL if status_match(p["status"], fact.get("status"), row["target"]) else SAT
    if rule == "CONSTRAINS":
        v = fact.get("value")
        if v is None:
            return UNK
        if p.get("min") is not None and v < p["min"] or p.get("max") is not None and v > p["max"]:
            return VIOL
        return SAT
    if rule == "EXCLUDES_STATE":  # brain metastases: value 'active' | 'any'
        v = fact.get("value")
        if v == "none":
            return SAT
        return VIOL if v == "active" or p.get("value") == "any" else SAT
    if rule == "REQUIRES_STATE":
        return SAT if fact.get("value") == p.get("value") else VIOL
    return UNK


def criterion_outcome(rows: list[dict]) -> tuple[str, float]:
    """Combine the rules of one criterion. REQUIRES_PRIOR targets are OR-ed; everything else is AND-ed.
    A violation below EXCLUDE_MIN_CONFIDENCE is reported as UNKNOWN (it can never exclude a trial)."""
    outcomes = []
    prior_req = [r for r in rows if r["rule"] == "REQUIRES_PRIOR"]
    if prior_req:
        ok = any(r.get("path") for r in prior_req)
        outcomes.append((SAT if ok else VIOL, max(r["params"]["confidence"] for r in prior_req)))
    outcomes += [(rule_outcome(r), r["params"]["confidence"]) for r in rows if r["rule"] != "REQUIRES_PRIOR"]
    viol = [c for o, c in outcomes if o == VIOL]
    if any(c >= EXCLUDE_MIN_CONFIDENCE for c in viol):
        return VIOL, max(viol)
    if viol or any(o == UNK for o, _ in outcomes):
        return UNK, max(c for _, c in outcomes)
    return SAT, max(c for _, c in outcomes)


def is_fit_rule(row: dict) -> bool:
    """Disease-defining rules: a satisfied one is positive evidence the trial is for this patient's disease subtype."""
    return row["rule"] == "REQUIRES_BIOMARKER" or (row["rule"] == "REQUIRES_STATE" and row["target"] == "Disease setting")


def trial_verdict(outcomes: list[str], fit: bool) -> str:
    """EXCLUDED on any confident violation; LIKELY_ELIGIBLE only with nothing unknown AND positive evidence of fit
    (a satisfied disease-defining criterion). A trial whose eligibility is all free text stays NEEDS_INFO."""
    if VIOL in outcomes:
        return "EXCLUDED"
    if UNK in outcomes or not fit:
        return "NEEDS_INFO"
    return "LIKELY_ELIGIBLE"
