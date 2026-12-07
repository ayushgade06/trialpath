# Architecture

```mermaid
flowchart LR
  subgraph build["Build (offline, reproducible)"]
    F["pipeline/fetch.py<br/>CT.gov API v2 + MeSH SPARQL"] --> R[("data/raw/*.json.gz")]
    R --> N["pipeline/normalize.py<br/>criteria split, facility keys, MeSH C04 edges"]
    N --> X["pipeline/extract_rules.py<br/>rules-v2 + lexicon"]
    X --> B["pipeline/build.py<br/>CSV → relate import → schema + enrich"]
    B --> S[("data/trialpath.rl")]
    S --> E["pipeline/export_web.py"] --> W[("web/public/data<br/>graph.json.gz · eligibility.json.gz · meta.json")]
  end
  Q[["queries/*.cypher<br/>(the only Cypher)"]]
  subgraph run["Run"]
    S --> CLI["trialpath CLI"]
    S --> MCP["trialpath-mcp (stdio)"]
    W --> WK["web worker<br/>Relate WASM, in memory"]
    WK <--> UI["React UI"]
    WK --> O[("OPFS<br/>saved profiles")]
  end
  Q -.-> CLI & MCP & WK
```

## One match

1. **Overlay.** The profile becomes a temporary `Patient` node with `HAS_CONDITION`, `RECEIVED`, `HAS_BIOMARKER` and
   `HAS_STATE` edges (`queries/patient_upsert.cypher`). Python wraps the match in a transaction that is always rolled
   back. WASM has no explicit transactions, so it deletes the overlay before and after.
2. **Candidates** (`candidates.cypher`). The patient's condition and its MeSH ancestors, then trials that study any
   of them, filtered by status, age and sex, with the distance to the nearest open site (`point.distance`).
3. **Rules** (`eval_prior_therapy.cypher`, `eval_rules.cypher`).
   - Prior-therapy rules are reached through the drug-class graph, so the evidence is the path itself.
   - All other rules are returned with the patient's matching fact, if there is one.
4. **Verdicts** (`trialpath/verdict.py` = `web/src/lib/verdict.ts`).
   - Each rule resolves to SATISFIED, VIOLATED or UNKNOWN.
   - A criterion is VIOLATED only if a rule with confidence ≥ 0.8 is violated.
   - A trial is EXCLUDED on any violated criterion. It is LIKELY_ELIGIBLE when nothing is violated or unknown and at
     least one "fit" rule (a biomarker or disease-setting requirement) is satisfied. Otherwise it is NEEDS_INFO.
5. **Questions** (`decisive_questions.cypher`). Concepts the patient hasn't answered, ranked by how many undecided
   trials point at them.

## Why the pieces are where they are

- **All Cypher in `queries/`.** The CLI, the MCP server and the browser run the same files, and the web parity test
  proves they agree, so the browser can't drift from the tested matcher.
- **Rules as edges, not properties.** `EXCLUDES_PRIOR` pointing at a `DrugClass` turns "no prior anti-HER2 ADC" into a
  graph reachability question, and the path is the explanation.
- **Confidence gates exclusion.** Extraction is imperfect. A wrong low-confidence rule costs one extra question; a wrong
  exclusion hides a trial. So only rules at confidence 0.8 or above may exclude.
- **The graph in memory, profiles in OPFS.** Measured: a rebuild beats reopening OPFS (see `docs/relate-notes.md` #5).
- **The worker owns the database.** The UI thread never blocks. `web/src/lib/client.ts` is a small promise RPC.

## Testing map

| Layer | Where |
|---|---|
| Parsing, extraction tables, gold-set regressions | `tests/test_extract.py` |
| Verdict logic (shared vectors) | `tests/vectors/verdict_cases.json` → `tests/test_verdict.py`, `web/tests/unit/verdict.test.ts` |
| Store: counts, points, constraints, overlay rollback, class closure | `tests/test_store.py` |
| Matcher goldens | `tests/test_golden.py` (`tests/make_golden.py` regenerates) |
| Browser engine = Python engine | `web/tests/unit/parity.test.ts` |
| MCP over stdio | `tests/test_mcp.py` |
| Real browser, accessibility, offline | `web/tests/e2e/meera.spec.ts` |
| Extraction precision | `eval/gold_score.py` → `EXTRACTION.md` |
