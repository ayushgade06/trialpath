# Notes on Relate 1.5.0 behaviour found while building TrialPath

Each entry was reproduced in this repo; the probe is the smallest statement that shows it.

| # | Observation | Probe | Workaround in TrialPath |
|---|---|---|---|
| 1 | `SEARCH` cannot start a query; it must follow a `MATCH` that binds the variable. | `SEARCH t IN (FULLTEXT INDEX trial_text FOR 'her2' LIMIT 3) SCORE AS s RETURN t` → `parse error: unexpected token "SEARCH"`; prefixing `MATCH (t:Trial)` works. | `queries/search_trials.cypher` starts with `MATCH (t:Trial)`. |
| 2 | `relate import` handled 128k nodes / 180k relationships from 25 CSV files in one pass, including two `BROADER` files with different ID groups (`Condition`, `DrugClass`) given as two `--relationships BROADER=` flags. | `make store` | None needed. |
| 3 | Python DB-API rollback discards an uncommitted overlay (a `Patient` subgraph) on a `.rl` store; reopening shows 0 patients. | see `tests/test_store.py::test_overlay_rolls_back` | Per-request patient overlay = `autocommit=False` + `rollback()`. |
