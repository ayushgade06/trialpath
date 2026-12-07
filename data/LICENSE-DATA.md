# Data sources and terms

| Data | Source | Where in this repo | Terms |
|---|---|---|---|
| Clinical trial records (snapshot 2026-12-07) | ClinicalTrials.gov API v2, U.S. National Library of Medicine | `data/raw/{breast,nsclc}/` (compressed API pages), `data/trialpath.rl`, `web/public/data/` | NLM provides ClinicalTrials.gov data without restriction; see the ClinicalTrials.gov Terms and Conditions. Records are as submitted by sponsors and may be out of date. Always check the live record. |
| Medical Subject Headings (MeSH) tree numbers | NLM MeSH RDF SPARQL endpoint (`id.nlm.nih.gov/mesh/sparql`) | `data/raw/mesh/tree.json.gz`, `Condition` nodes and `BROADER` edges | MeSH is produced by NLM and may be used under the NLM terms for MeSH; attribution: "Medical Subject Headings, U.S. National Library of Medicine." |
| Drug, drug-class, biomarker lexicon | Written for this project | `pipeline/lexicon/*.csv` | Apache-2.0, like the code. Curated by a non-clinician; **not yet medically reviewed**. |
| Personas | Written for this project | `profiles/*.json` | Fictional people; Apache-2.0. |
| City coordinates | Written for this project (57 cities) | `trialpath/cities.json` | Apache-2.0. |

This repository does not endorse any trial or sponsor. TrialPath is not affiliated with NLM, NIH or Neo4j.
