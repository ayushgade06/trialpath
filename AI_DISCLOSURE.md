# AI tools disclosure

| What | Tool | How it was used |
|---|---|---|
| Code, tests, docs, UI | Claude Code (Claude Opus 5.5) | Wrote most of the code under the author's direction, from the project plan. The author chose the project, scope, design direction and acceptance criteria, and reviews the output. |
| Extraction gold-set labels (`eval/gold_criteria.jsonl`) | A Claude subagent | Labelled 200 sampled criteria against a written rubric. **Pending human review**: no clinician or trained annotator has signed them off. `EXTRACTION.md` says so above its numbers. |
| The running product | None | No model is called at match time or at build time. Rule extraction is regular expressions plus a curated lexicon (`pipeline/extract_rules.py`); matching is Cypher (`queries/`). |

No API key was used or committed. Reused code: none beyond the open-source dependencies in `pyproject.toml` and
`web/package.json`.
