"""TrialPath domain MCP server (stdio). Read-only tools that return verdicts with graph evidence paths, not prose."""
import asyncio, functools, json, pathlib
from concurrent.futures import ThreadPoolExecutor
from mcp.server.mcpserver import MCPServer
from trialpath.matcher import DISCLAIMER, Matcher, ProfileError, as_json
from trialpath.store import ROOT, Store, manifest

SCHEMA = json.loads((ROOT / "schemas" / "profile.schema.json").read_text())
MAX_RESULTS = 20
mcp = MCPServer("trialpath", instructions=(
    "TrialPath matches a patient profile against ~3,900 recruiting breast and non-small-cell lung cancer trials "
    "(ClinicalTrials.gov snapshot) using a Relate graph. Verdicts are deterministic. Always relay the evidence path and "
    "the disclaimer; never call a trial 'eligible', only 'likely eligible'. Profile JSON schema: " + json.dumps(SCHEMA)))
_matcher: Matcher | None = None
# A Relate connection is thread-affine and the store file takes one connection per process,
# so every tool runs on this single thread, which owns the only connection.
_DB = ThreadPoolExecutor(max_workers=1, thread_name_prefix="relate")


def matcher() -> Matcher:
    global _matcher
    _matcher = _matcher or Matcher()
    return _matcher


def on_db_thread(fn):
    @functools.wraps(fn)
    async def run(*args, **kwargs):
        return await asyncio.get_running_loop().run_in_executor(_DB, functools.partial(fn, *args, **kwargs))
    return run


def _envelope(payload: dict) -> dict:
    return {**payload, "snapshot_date": manifest().get("snapshot_date"), "disclaimer": DISCLAIMER}


def _error(kind: str, message: str) -> dict:
    return _envelope({"error": {"kind": kind, "message": message}})


def _summary(t) -> dict:
    return {"nct_id": t.nct_id, "title": t.title, "phase": t.phase, "verdict": t.verdict, "km": t.km,
            "satisfied": t.satisfied, "unknown": t.unknown, "violated": t.violated,
            "violated_reasons": [{"criterion": c.text, "evidence_path": [r.get("path") or [r["target"], r["params"]] for r in c.rules]}
                                 for c in t.criteria if c.outcome == "VIOLATED"],
            "url": f"https://clinicaltrials.gov/study/{t.nct_id}"}


@mcp.tool()
@on_db_thread
def find_trials(profile: dict, limit: int = 10, verdict: str | None = None) -> dict:
    """Rank recruiting trials for a patient profile. Returns the funnel counts and the top trials with verdict
    (LIKELY_ELIGIBLE | NEEDS_INFO | EXCLUDED), nearest-site km, criterion counts and, for exclusions, the criterion text
    and graph evidence path. Optional `verdict` filters to one bucket. `limit` is capped at 20."""
    try:
        r = matcher().match(profile)
    except ProfileError as e:
        return _error("invalid_profile", str(e))
    rows = [t for t in r["results"] if verdict is None or t.verdict == verdict][: max(1, min(limit, MAX_RESULTS))]
    return _envelope({"funnel": r["funnel"], "trials": [_summary(t) for t in rows]})


@mcp.tool()
@on_db_thread
def explain_trial(nct_id: str, profile: dict) -> dict:
    """Explain one trial for a profile: every structured criterion with outcome (SATISFIED | UNKNOWN | VIOLATED),
    the original sentence, confidence, and the graph evidence path (e.g. patient → trastuzumab emtansine → Anti-HER2 ADC ← criterion).
    Also returns the nearest sites with distance."""
    try:
        r = matcher().explain(nct_id.strip().upper(), profile)
    except ProfileError as e:
        return _error("invalid_profile", str(e))
    except LookupError as e:
        return _error("not_found", str(e))
    res = r["result"]
    return _envelope({
        "nct_id": res.nct_id, "title": res.title, "verdict": res.verdict, "url": r["trial"]["url"],
        "criteria": [{"text": c.text, "section": c.section, "outcome": c.outcome, "confidence": c.confidence,
                      "evidence": [{"rule": x["rule"], "target": x["target"], "path": x["path"], "params": x["params"], "patient_fact": x["fact"]}
                                   for x in c.rules]} for c in res.criteria],
        "free_text_criteria_to_review": sum(1 for c in r["trial"]["criteria"] if not c["structured"]),
        "sites": r["sites"][:10]})


@mcp.tool()
@on_db_thread
def decisive_questions(profile: dict) -> dict:
    """The facts missing from the profile that decide the most NEEDS_INFO trials: what to ask the oncologist next."""
    try:
        r = matcher().match(profile)
    except ProfileError as e:
        return _error("invalid_profile", str(e))
    return _envelope({"questions": r["questions"], "needs_info_trials": r["funnel"]["NEEDS_INFO"]})


@mcp.tool()
@on_db_thread
def search_trials(query: str, limit: int = 10) -> dict:
    """Full-text (BM25) search over trial titles and conditions in the snapshot, e.g. 'HER2-low antibody drug conjugate'."""
    if not query.strip():
        return _error("invalid_query", "query must not be empty")
    try:
        hits = matcher().store.run("search_trials", query=query, limit=max(1, min(limit, MAX_RESULTS)))
    except Exception as e:  # malformed full-text syntax from the agent
        matcher().store.rollback()
        return _error("search_failed", str(e))
    return _envelope({"hits": hits})


def main():
    mcp.run()


if __name__ == "__main__":
    main()
