# Changelog

## 0.1.0 (2026-12-07)

- **Data**: 3,906 recruiting breast and NSCLC trials from ClinicalTrials.gov, the MeSH Neoplasms hierarchy,
  23,751 geolocated facilities, and a 117-drug / 49-class lexicon, in a single-file Relate store
  (`data/trialpath.rl`) built with `relate import`.
- **Extraction (`rules-v2`)**: seven rule types with confidence. Only rules at confidence 0.8 or above can exclude.
  Gold-set precision for exclusion-capable rules: 86% for v1; 94% for v2 on the same sample.
- **Matcher**: Python CLI (`trialpath match | explain | questions | demo | stats | cypher`) and verdict logic
  shared with the browser through test vectors.
- **Web**: in-browser Relate WASM app with evidence routes, an ask-next rail, a print sheet, and saved profiles in
  OPFS. Strict CSP; nothing leaves the device.
- **MCP**: `trialpath-mcp`, with four read-only tools and an agent skill in `skills/trialpath`.
- **Tests**: 120 Python tests, WASM parity against the Python goldens, and a Playwright E2E with axe and offline
  checks.
