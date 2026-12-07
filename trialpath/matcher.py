"""Deterministic matcher: Patient overlay -> candidates -> per-criterion evaluation -> verdicts -> decisive questions."""
import json, pathlib
from dataclasses import dataclass, field, asdict
import jsonschema
from trialpath.store import Store, ROOT
from trialpath.verdict import criterion_outcome, trial_verdict, is_fit_rule, SAT, VIOL, UNK

STATUSES = ["RECRUITING", "NOT_YET_RECRUITING"]
CITIES = {c["name"].lower(): c for c in json.loads((pathlib.Path(__file__).parent / "cities.json").read_text(encoding="utf-8"))}
SCHEMA = json.loads((ROOT / "schemas" / "profile.schema.json").read_text()) if (ROOT / "schemas").exists() else None
STATE_KEYS = {"ecog": "ECOG performance status", "prior_lines": "Prior lines of therapy", "setting": "Disease setting",
              "measurable": "Measurable disease (RECIST)", "brain_mets": "Brain metastases"}
VERDICT_ORDER = {"LIKELY_ELIGIBLE": 0, "NEEDS_INFO": 1, "EXCLUDED": 2}
DISCLAIMER = ("TrialPath is decision support for a conversation with a clinician, not medical advice. "
              "'Likely eligible' is never 'eligible': the trial team decides. Data: ClinicalTrials.gov snapshot.")


class ProfileError(ValueError):
    pass


def to_params(profile: dict, pid: str = "patient") -> dict:
    """Validate a profile and turn it into patient_upsert.cypher parameters."""
    if SCHEMA:
        try:
            jsonschema.validate(profile, SCHEMA)
        except jsonschema.ValidationError as e:
            raise ProfileError(f"invalid profile: {e.message} at {'/'.join(map(str, e.path)) or '(root)'}") from None
    lat, lon = profile.get("lat"), profile.get("lon")
    if lat is None and profile.get("city"):
        city = CITIES.get(profile["city"].lower())
        if not city:
            raise ProfileError(f"unknown city {profile['city']!r}; pass lat/lon or one of: {', '.join(c['name'] for c in CITIES.values())}")
        lat, lon = city["lat"], city["lon"]
    bios = []
    for name, v in (profile.get("biomarkers") or {}).items():
        v = {"status": v} if isinstance(v, str) else v
        bios.append({"name": name, "status": v["status"], "value": v.get("value")})
    states = [{"name": concept, "value": profile[k]} for k, concept in STATE_KEYS.items() if profile.get(k) is not None]
    return {"pid": pid, "age": profile["age"], "sex": profile["sex"], "max_km": profile.get("max_km"), "lat": lat, "lon": lon,
            "conditions": profile["conditions"], "drugs": profile.get("drugs") or [], "biomarkers": bios, "states": states}


@dataclass
class Criterion:
    crit: str
    section: str
    text: str
    outcome: str
    confidence: float
    rules: list = field(default_factory=list)


@dataclass
class TrialResult:
    nct_id: str
    title: str
    phase: str
    status: str
    km: float | None
    via: list
    verdict: str = "NEEDS_INFO"
    satisfied: int = 0
    unknown: int = 0
    violated: int = 0
    criteria: list = field(default_factory=list)

    @property
    def reasons(self) -> list[str]:
        return [c.text for c in self.criteria if c.outcome == VIOL]


def evaluate(cands: list[dict], prior_rows: list[dict], rule_rows: list[dict]) -> list[TrialResult]:
    """Pure function shared in spirit with web/src/match.ts: join rule rows with evidence paths, compute outcomes, rank."""
    paths = {}
    for p in prior_rows:
        paths.setdefault((p["crit"], p["rule"], p["target"]), p["evidence"])
    by_trial: dict[str, dict[str, list]] = {}
    meta = {}
    for r in rule_rows:
        r = dict(r, path=paths.get((r["crit"], r["rule"], r["target"])))
        by_trial.setdefault(r["nct_id"], {}).setdefault(r["crit"], []).append(r)
        meta[r["crit"]] = (r["section"], r["text"])
    results = []
    for c in cands:
        t = TrialResult(c["nct_id"], c["title"], c["phase"], c["status"], c["km"], c["via"])
        for crit, rows in by_trial.get(c["nct_id"], {}).items():
            outcome, conf = criterion_outcome(rows)
            t.criteria.append(Criterion(crit, meta[crit][0], meta[crit][1], outcome, conf,
                                        [{k: r[k] for k in ("rule", "target", "params", "fact", "path")} for r in rows]))
        outs = [c.outcome for c in t.criteria]
        fit = any(c.outcome == SAT and any(is_fit_rule(r) for r in c.rules) for c in t.criteria)
        t.verdict = trial_verdict(outs, fit)
        t.satisfied, t.unknown, t.violated = outs.count(SAT), outs.count(UNK), outs.count(VIOL)
        results.append(t)
    results.sort(key=lambda t: (VERDICT_ORDER[t.verdict], -t.satisfied, t.km if t.km is not None else 1e9,
                                -int(max([ch for ch in t.phase if ch.isdigit()] or ["0"]))))
    return results


class Matcher:
    def __init__(self, store: Store | None = None):
        self.store = store or Store()

    def _with_patient(self, profile: dict, fn):
        params = to_params(profile)
        try:
            self.store.run("patient_upsert", **params)
            return fn(params)
        finally:
            self.store.rollback()  # the Patient never reaches the committed store

    def match(self, profile: dict) -> dict:
        def go(params):
            cands = self.store.run("candidates", pid=params["pid"], statuses=STATUSES)
            near = [c for c in cands if params["max_km"] is None or (c["km"] is not None and c["km"] <= params["max_km"])]
            tids = [c["nct_id"] for c in near]
            prior = self.store.run("eval_prior_therapy", pid=params["pid"], tids=tids)
            rules = self.store.run("eval_rules", pid=params["pid"], tids=tids)
            results = evaluate(near, prior, rules)
            undecided = [t.nct_id for t in results if t.verdict == "NEEDS_INFO"]
            questions = self.store.run("decisive_questions", pid=params["pid"], tids=undecided)
            counts = {v: sum(1 for t in results if t.verdict == v) for v in VERDICT_ORDER}
            return {"funnel": {"studied": len(cands), "nearby": len(near), **counts}, "results": results, "questions": questions}
        return self._with_patient(profile, go)

    def explain(self, nct_id: str, profile: dict) -> dict:
        def go(params):
            detail = self.store.run("trial_detail", nct_id=nct_id)
            if not detail:
                raise LookupError(f"trial {nct_id} not in the snapshot")
            cand = {"nct_id": nct_id, "title": detail[0]["title"], "phase": detail[0]["phase"], "status": detail[0]["status"],
                    "km": None, "via": detail[0]["conditions"]}
            prior = self.store.run("eval_prior_therapy", pid=params["pid"], tids=[nct_id])
            rules = self.store.run("eval_rules", pid=params["pid"], tids=[nct_id])
            result = evaluate([cand], prior, rules)[0]
            sites = self.store.run("trial_sites", nct_id=nct_id, lat=params["lat"], lon=params["lon"])
            return {"trial": detail[0], "result": result, "sites": sites}
        return self._with_patient(profile, go)


def as_json(obj):
    if isinstance(obj, TrialResult):
        return {**asdict(obj), "reasons": obj.reasons}
    raise TypeError(type(obj))
