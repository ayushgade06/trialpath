---
name: trialpath
description: Find recruiting breast-cancer and non-small-cell lung cancer clinical trials for a patient, explain each verdict as a graph evidence path, and list the questions to ask the oncologist next. Use when someone asks which trials a patient might qualify for, why a trial excludes them, or what information would change the answer. Works offline over a committed ClinicalTrials.gov snapshot via the TrialPath MCP server.
---

# TrialPath

TrialPath matches a patient profile against ~3,900 recruiting breast and NSCLC trials in a Relate graph. Verdicts are
deterministic Cypher, not model output. Your job is to collect the profile, call the tools, and relay what they return
faithfully.

## Connect

```json
{ "mcpServers": { "trialpath": { "command": "uv", "args": ["run", "--directory", "/path/to/trialpath", "trialpath-mcp"] } } }
```

Tools: `find_trials`, `explain_trial`, `decisive_questions`, `search_trials`. All are read-only.

## Build the profile

Ask only for what the person knows. Leave anything unknown out: unknowns become questions, never guesses.

| Field | Example | Notes |
|---|---|---|
| `age`, `sex` | `61`, `"FEMALE"` | required |
| `conditions` | `["D001943"]` | MeSH ID: breast `D001943`, NSCLC `D002289`, triple-negative `D064726` |
| `drugs` | `["trastuzumab", "trastuzumab emtansine"]` | generic or brand names; the graph maps them to classes |
| `biomarkers` | `{"HER2": "positive", "PD-L1 expression": {"status": "positive", "value": 60}}` | status `positive`, `negative` or `low` |
| `ecog`, `prior_lines` | `1`, `2` | integers |
| `brain_mets` | `"none"`, `"treated_stable"`, `"active"` | |
| `measurable` | `"yes"` / `"no"` | RECIST |
| `setting` | `"early"` / `"metastatic"` | |
| `city`, `max_km` | `"Pune"`, `300` | omit `max_km` for anywhere |

The full JSON schema is in the server instructions.

## Workflow

1. `find_trials(profile)`, then report the funnel in one sentence ("116 likely eligible, 981 need more information, 691 excluded").
2. For any trial the person cares about, `explain_trial(nct_id, profile)` and show the evidence path for each
   decisive criterion, e.g. `patient → trastuzumab emtansine → Anti-HER2 ADC ← Exclusion rule 4`, with the quoted criterion.
3. `decisive_questions(profile)`, then offer the top two or three as questions for the oncologist. When the person answers,
   update the profile and call `find_trials` again to show what changed.

## Rules

- Say "likely eligible", never "eligible". Only the trial team decides eligibility.
- Always include the disclaimer returned with every response, and the snapshot date.
- Quote criteria exactly as returned. Do not paraphrase a criterion into a stronger claim.
- Low-confidence rules can only produce UNKNOWN. Do not present an UNKNOWN as an exclusion.
- Link the official record (`https://clinicaltrials.gov/study/<NCT>`) and suggest confirming with the site.
- Do not give treatment advice.
