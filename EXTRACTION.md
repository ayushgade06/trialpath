# Extraction quality

Measured on a 200-criterion gold set drawn by `eval/gold_sample.py` (seed 7, stratified: 90 criteria with an
exclusion-capable rule, 50 with only low-confidence rules, 60 with no rule but a keyword hinting at one).

> **Labels are AI-assisted and pending human review.** A Claude subagent labelled `eval/gold_criteria.jsonl`
> against a written rubric (a rule must apply to all participants, with the right polarity, target and threshold).
> No clinician or trained annotator has signed them off yet. Treat the numbers as indicative.

`rules-v1` is what was labelled. `rules-v2` is the current extractor, re-run on the same sentences: its fixes
were designed after reading the v1 errors, so its column is optimistic (it is scored on the data that shaped it).

## Precision

| Rule tier | What it can do | `rules-v1` | `rules-v2` (same sample) |
|---|---|---|---|
| Exclusion-capable (confidence ≥ 0.8) | mark a trial EXCLUDED | 86% (98/114) | 94% (102/109) |
| Question-only (confidence < 0.8) | turn a criterion into a question | 38% (28/74) | 36% (28/78) |

`rules-v2` produced 0 exclusion-capable rule(s) on this sample that v1 did not, so they have no label.

### Exclusion-capable rules by type

| Rule | `rules-v1` | `rules-v2` |
|---|---|---|
| `CONSTRAINS` | 100% (22/22) | 100% (22/22) |
| `EXCLUDES_BIOMARKER` | 20% (1/5) | 80% (4/5) |
| `EXCLUDES_PRIOR` | 92% (11/12) | 92% (11/12) |
| `EXCLUDES_STATE` | 85% (11/13) | 85% (11/13) |
| `REQUIRES_BIOMARKER` | 82% (27/33) | 90% (28/31) |
| `REQUIRES_PRIOR` | 0% (0/2) | n/a |
| `REQUIRES_STATE` | 96% (26/27) | 100% (26/26) |

### Error types among wrong exclusion-capable `rules-v1` rules

- scope: 6
- polarity: 4
- other: 2
- not_a_requirement: 2
- target: 1
- threshold: 1

## Recall (estimate)

Correct `rules-v1` rules ÷ (correct rules + rules the labeller says were missed) = **75%**.
Missed rules by type: `EXCLUDES_PRIOR` 14, `REQUIRES_STATE` 10, `EXCLUDES_BIOMARKER` 6, `CONSTRAINS` 5, `REQUIRES_BIOMARKER` 4, `EXCLUDES_STATE` 2, `REQUIRES_PRIOR` 2.
This overstates true recall: the sample only covers sentences the extractor or a keyword filter touched.

## Exclusion-capable rules still wrong in `rules-v2`

| Criterion | Rule | Target | Why wrong |
|---|---|---|---|
| NCT05504707-E13 | `EXCLUDES_BIOMARKER` | HER2 | About prior HER2-primed DC1 therapy, not HER2 biomarker status |
| NCT06508216-I9 | `REQUIRES_BIOMARKER` | BRCA1/2 mutation | Conditional clause; BRCA mutation not required for all |
| NCT05085028-E3 | `EXCLUDES_PRIOR` | pembrolizumab | Pembrolizumab is context; exclusion is about synchronous cancer |
| NCT05430399-I9 | `REQUIRES_BIOMARKER` | Hormone receptor (ER/PR) | 'For HR+ patients' conditions a subgroup; HR+ not required of all |
| NCT05142189-E6 | `EXCLUDES_STATE` | Brain metastases | Fragment of an exception for brain lesions; does not exclude all brain metastases |
| NCT07554573-I26 | `REQUIRES_BIOMARKER` | Hormone receptor (ER/PR) | Background statement about ER/PgR+ DCIS, not an eligibility requirement |
| NCT06764940-E2 | `EXCLUDES_STATE` | Brain metastases | Only lesions needing immediate local therapy; should be active, not any |

Fixed since `rules-v1` (each with a regression case in `tests/test_extract.py`): `HR - positive` read as
negative; negation anywhere in a sentence flipping a driver-gene list; bullets ending in "or" (one alternative of a
list) and drugs given as examples ("including…") are now question-only.

Regenerate: `make gold`.
