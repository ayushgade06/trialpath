# TrialPath

**Every recruiting trial open to a cancer patient, the reason each other one isn't, and the question that would change it.**

TrialPath matches a patient profile against 3,906 recruiting breast-cancer and non-small-cell lung cancer trials from
ClinicalTrials.gov. The trials, the MeSH disease hierarchy, drug classes, biomarkers, eligibility rules and 23,751
geolocated hospitals form one Relate graph. Every verdict is a path through that graph you can read:

```
This patient ──received──▶ trastuzumab emtansine ──is a──▶ Anti-HER2 ADC ◀──excludes── Exclusion rule 4
```

It runs three ways on the same Cypher files in [`queries/`](queries): in the browser (Relate WASM, nothing leaves
the device), as a CLI over a committed single-file store, and as an MCP server for AI agents.

> TrialPath prepares a conversation with an oncologist. It is not medical advice. "Likely eligible" means every rule we
> could read is met; many criteria are free text, and the trial team decides eligibility.

[![ci](../../actions/workflows/ci.yml/badge.svg)](../../actions/workflows/ci.yml)

## Overview

A family member hears "you might qualify for a trial" and finds 1,788 recruiting breast-cancer studies, each with
30 to 80 eligibility bullets. TrialPath reads those bullets into graph rules and sorts every trial into:

- **Likely eligible**: every rule we could read is met, including at least one that fits the patient's disease (a
  required biomarker or disease setting).
- **Needs info**: the decision depends on a fact the profile doesn't have yet.
- **Excluded**: a high-confidence rule rules the patient out, shown with the quoted criterion and its graph path.

The **Ask the oncologist** rail ranks missing facts by how many undecided trials each one settles. Answer one and the
results re-match on the device in about half a second: for the demo persona, "no brain metastases" moves 50 trials
from *needs info* to *likely eligible*.

Three fictional personas ship with the app (`profiles/`): Meera's mother (61, HER2+ metastatic breast cancer after
trastuzumab and T-DM1, Pune), Rahul (54, EGFR+ NSCLC progressing on osimertinib, Mumbai) and Ana (42, newly diagnosed
early triple-negative breast cancer, Boston).

### Why a graph?

Three questions that are one query each here, and awkward in a flat table:

1. **Hierarchy closure.** A trial for "Neoplasms by site" also studies breast cancer. `queries/candidates.cypher`
   walks MeSH `BROADER` edges with a quantified path pattern:
   `(p)-[:HAS_CONDITION]->(:Condition)-[:BROADER]->{0,8}(c)<-[:STUDIES]-(t:Trial)`.
2. **Class-based exclusion.** "No prior anti-HER2 antibody-drug conjugate" excludes someone who received Kadcyla
   because `trastuzumab emtansine -IN_CLASS-> Anti-HER2 ADC`. `queries/eval_prior_therapy.cypher` returns the path
   itself as evidence: `(p)-[:RECEIVED]->(:Drug)-[:IN_CLASS|BROADER]->{0,4}(k)<-[:EXCLUDES_PRIOR|REQUIRES_PRIOR]-(cr)`.
3. **Decisive questions.** `queries/decisive_questions.cypher` counts, per concept the patient hasn't answered, the
   distinct undecided trials whose rules point at it (`NOT EXISTS { (patient)-[:HAS_BIOMARKER|HAS_STATE]->(x) }`).

## Mode

| Surface | Relate mode | Why |
|---|---|---|
| CLI, MCP server, tests | **Single file**: `data/trialpath.rl` (27 MB, committed), opened with `relate-db` 1.5.0 | Judges clone and run with no build and no key. One file is the whole dataset, versioned with the code. |
| Browser | **In memory** (`@relate/relate-wasm` 1.5.0 in a dedicated worker). Saved profiles in **OPFS** (`opfs://trialpath-profiles`) | Matching never touches the network, so a patient profile cannot leave the device. The strict CSP (`connect-src 'self'`) enforces it. |

Each match adds the patient as a temporary subgraph and evaluates rules against it in Cypher. In Python the overlay is
a transaction that is always rolled back. In WASM, which has no explicit transactions, it is created and then always
deleted.

The browser rebuilds the graph from a 2.7 MB gzipped export (43k nodes, 92k relationships: structured criteria and
open sites only) on each visit. That takes 10–15 s in headless Chromium. Keeping the graph in OPFS was measured and
was slower: reopening it and running the first match took about 24 s in Chrome
([notes](docs/relate-notes.md)). So OPFS holds only saved profiles.

## Data model

```mermaid
graph LR
  Trial -- STUDIES --> Condition
  Condition -- BROADER --> Condition
  Trial -- RECRUITS_AT --> Facility
  Trial -- TESTS --> Intervention
  Intervention -- SAME_AS --> Drug
  Drug -- IN_CLASS --> DrugClass
  DrugClass -- BROADER --> DrugClass
  Trial -- HAS_CRITERION --> Criterion
  Criterion -- "EXCLUDES_PRIOR / REQUIRES_PRIOR" --> Drug
  Criterion -- "EXCLUDES_PRIOR / REQUIRES_PRIOR" --> DrugClass
  Criterion -- "REQUIRES_BIOMARKER / EXCLUDES_BIOMARKER" --> Biomarker
  Criterion -- "CONSTRAINS / REQUIRES_STATE / EXCLUDES_STATE" --> Concept
  Patient -. "HAS_CONDITION, RECEIVED, HAS_BIOMARKER, HAS_STATE (per match, discarded)" .-> Condition
```

| Label | Count | What it is |
|---|---:|---|
| `Trial` | 3,906 | Recruiting or not-yet-recruiting interventional breast/NSCLC study (`nct_id`, phase, age/sex limits) |
| `Criterion` | 93,884 | One eligibility bullet with its text; 11,732 carry at least one rule edge (`structured`) |
| `Facility` | 23,751 | Hospital with a `POINT` location (87% of trials geolocated) |
| `Intervention` | 5,242 | What a trial tests; `SAME_AS` links known drugs |
| `Condition` | 1,213 | MeSH descriptor; `BROADER` edges from MeSH tree numbers, Neoplasms branch (C04) |
| `Drug` / `DrugClass` | 117 / 49 | Curated lexicon with brand names and class hierarchy (`pipeline/lexicon/`) |
| `Biomarker` | 11 | HER2, HER2-low, ER/PR, EGFR, ALK, ROS1, KRAS G12C, PD-L1, BRCA1/2, PIK3CA, ESR1 |
| `Concept` | 5 | ECOG, brain metastases, measurable disease, prior lines, disease setting |

128,178 nodes and 181,614 relationships in total. Rule edges carry `confidence` and the matched phrase. Counts and the
snapshot date are in [`data/MANIFEST.json`](data/MANIFEST.json).

**Verdict logic** (`trialpath/verdict.py`, ported 1:1 to `web/src/lib/verdict.ts` and checked by shared test vectors):
each criterion is SATISFIED, VIOLATED or UNKNOWN. A violation counts only when the rule's confidence is ≥ 0.8;
anything less can only ask a question.

## Quickstart (no key)

Needs [uv](https://docs.astral.sh/uv/) and Python 3.12+. No API key, no network after cloning.

```bash
git clone <this repo> && cd trialpath
uv sync
uv run trialpath demo
```

That runs Meera's persona on the committed store (about 4 s, mostly opening the store). More:

```bash
uv run trialpath match --profile profiles/nsclc_egfr.json --limit 10
uv run trialpath explain NCT05579366 --profile profiles/meera_mom.json   # evidence path per criterion
uv run trialpath questions --profile profiles/naive_tnbc.json
uv run trialpath cypher "MATCH (d:Drug)-[:IN_CLASS]->(c) RETURN c.name, count(d) ORDER BY count(d) DESC LIMIT 5"
uv run pytest -q                                                         # 120 tests
```

**Web app** (Node 22+):

```bash
cd web && npm ci && npm run build && npx vite preview    # http://localhost:4173
npx vitest run          # verdict vectors + WASM parity with the Python goldens
npx playwright test     # real browser: funnel, drawer, axe WCAG 2 AA, no network after load
```

`make verify` runs all of it. Rebuilding the data from source (`make data store web-data`) needs the Relate CLI
1.5.0 (`make relate-cli`, or the install guide at relatedb.ai).

## Hosted demo

**https://trialpath-blush.vercel.app/**: built from `web/` and deployed by Vercel. A mirror at https://ayushgade06.github.io/trialpath/ is deployed by `.github/workflows/pages.yml` on every push to `main`. The site is static (no server code); the first load downloads ~7 MB and builds the graph in your browser.

## Agent / MCP setup

`trialpath-mcp` is a stdio MCP server with four read-only tools: `find_trials`, `explain_trial`,
`decisive_questions` and `search_trials` (BM25 full-text). Every response carries the snapshot date and the
disclaimer, and errors come back as `{error: {kind, message}}`.

```json
{
  "mcpServers": {
    "trialpath": { "command": "uv", "args": ["run", "--directory", "/absolute/path/to/trialpath", "trialpath-mcp"] }
  }
}
```

The agent skill in [`skills/trialpath/SKILL.md`](skills/trialpath/SKILL.md) tells an assistant how to collect a profile,
relay evidence paths, and never say "eligible". For free-form Cypher over the same store, Relate's own server works too:
`relate serve --mcp stdio --database data/trialpath.rl`.

## LLM usage

None. The matcher, the rule extraction and the web app are deterministic code and Cypher; no model runs at match
time or build time, and no key is needed anywhere. `.env.example` exists only to say so. An LLM-assisted extraction
pass was planned as optional and was not built.

## Evaluation

Extraction quality on a 200-criterion stratified gold set ([`EXTRACTION.md`](EXTRACTION.md), `make gold`):

| Rule tier | What it can do | rules-v1 (labelled) | rules-v2 (current, same sample) |
|---|---|---|---|
| Confidence ≥ 0.8 | mark a trial EXCLUDED | 86% (98/114) | 94% (102/109) |
| Confidence < 0.8 | turn a criterion into a question | 38% (28/74) | see EXTRACTION.md |

- **Labels are AI-assisted and pending human review**: a Claude subagent labelled the set against a written rubric.
- The v2 fixes were designed after reading the v1 errors, so the v2 column is optimistic.
- Estimated recall is 75%. That overstates true recall, because the sample only covers sentences the extractor or a
  keyword filter touched.

Engine checks:
- The browser engine reproduces the Python matcher's verdicts, funnels and questions for all three personas
  (`web/tests/unit/parity.test.ts` against `tests/golden/`).
- Matching takes 0.4–1.8 s per persona in Python, and 0.5–1.4 s per re-match in the browser after load.

The planned retrieval benchmark on TREC Clinical Trials 2021/2022 was not run.

## Limitations

- **Coverage.** Only 11,732 of 93,884 criteria (12.5%) are machine-readable. Everything else is shown as free text
  "to review with the trial team". Lab values, organ function, comorbidities and washout windows are not modelled.
- **Extraction errors.** Remaining wrong exclusion-capable rules are mostly scope errors: a rule written for one cohort
  of a basket trial applied to all participants. Each one is visible, quoted and linked to the official record.
- **Snapshot.** ClinicalTrials.gov on 2026-12-07; statuses and sites change weekly. Only sites listed as recruiting,
  not yet recruiting, or unknown status count toward distance.
- **Scope.** Breast cancer and NSCLC; 57 cities for location; English-language criteria.
- **Drug lexicon.** 117 drugs and 49 classes, curated by a non-clinician and **not yet medically reviewed**.
- **Browser load.** 10–15 s on each visit (see Mode).
- **Not medical advice.** No treatment recommendations; verdicts say "likely eligible" at most.

## AI tools disclosure

See [`AI_DISCLOSURE.md`](AI_DISCLOSURE.md). In short: the code, tests and docs were written with Claude Code
(Claude Opus 5.5) directed by the author, and the gold-set labels were produced by a Claude subagent and are pending
human review. Nothing in the running product calls a model.

## Third-party data & licenses

Code: Apache-2.0 ([`LICENSE`](LICENSE)). Data sources and terms: [`data/LICENSE-DATA.md`](data/LICENSE-DATA.md).
ClinicalTrials.gov and MeSH are from the U.S. National Library of Medicine. Fonts: Atkinson Hyperlegible and JetBrains
Mono (SIL OFL). Icons: Lucide (ISC).

Pinned versions: `relate-db==1.5.0`, `@relate/relate-wasm@1.5.0`, Relate CLI v1.5.0 (`bin/`, used for
`relate import`), `mcp` 2.x. Lockfiles: `uv.lock`, `web/package-lock.json`.

## Feedback to Relate

Six findings from this build, each reproduced, are in [`docs/relate-notes.md`](docs/relate-notes.md):
- `SEARCH` must follow a `MATCH`.
- Python connections are thread-affine, and a store accepts one connection per process.
- An OPFS reopen is slower than an in-memory rebuild, and its format is not the native `.rl`.
- WASM bulk-load throughput.
