"""Table-driven extraction cases: (section, text, expected set of (rel, target, key-prop) with confidence >= 0.8).
Cases marked low=True must produce rules, but only below the exclusion threshold."""
import pytest
from pipeline.extract_rules import extract
from pipeline.normalize import parse_age, split_criteria

HI = [
    ("exclusion", "Prior treatment with T-DM1 or other anti-HER2 ADC", {("EXCLUDES_PRIOR", "trastuzumab emtansine"), ("EXCLUDES_PRIOR", "Anti-HER2 ADC")}),
    ("exclusion", "Previous treatment with a CDK4/6 inhibitor", {("EXCLUDES_PRIOR", "CDK4/6 inhibitor")}),
    ("exclusion", "Prior exposure to anthracyclines, taxanes, or platinum agents.", {("EXCLUDES_PRIOR", "Platinum agent")}),
    ("exclusion", "Prior therapy with a topoisomerase 1 inhibitor-based antibody drug conjugate.", {("EXCLUDES_PRIOR", "Topoisomerase I inhibitor payload ADC")}),
    ("exclusion", "Received prior osimertinib", {("EXCLUDES_PRIOR", "osimertinib")}),
    ("exclusion", "Prior treatment with any KRAS G12C inhibitor", {("EXCLUDES_PRIOR", "KRAS G12C inhibitor")}),
    ("exclusion", "Previous treatment with immune checkpoint inhibitors (anti-PD-1, anti-CTLA-4)", {("EXCLUDES_PRIOR", "Immune checkpoint inhibitor"), ("EXCLUDES_PRIOR", "PD-1 inhibitor"), ("EXCLUDES_PRIOR", "CTLA-4 inhibitor")}),
    ("inclusion", "No prior treatment with pembrolizumab", {("EXCLUDES_PRIOR", "pembrolizumab")}),
    ("inclusion", "Patients must have received prior platinum-based chemotherapy", {("REQUIRES_PRIOR", "Platinum agent")}),
    ("inclusion", "Patients must have progressed on a prior KRAS G12C inhibitor as monotherapy or as combination therapy.", {("REQUIRES_PRIOR", "KRAS G12C inhibitor")}),
    ("inclusion", "ECOG performance status 0-1.", {("CONSTRAINS", "ECOG performance status", 1)}),
    ("inclusion", "ECOG Performance Status ≤ 2", {("CONSTRAINS", "ECOG performance status", 2)}),
    ("inclusion", "Eastern Cooperative Oncology Group (ECOG) performance status of 0 or 1", {("CONSTRAINS", "ECOG performance status", 1)}),
    ("inclusion", "ECOG PS < 2", {("CONSTRAINS", "ECOG performance status", 1)}),
    ("exclusion", "ECOG performance status ≥ 2", {("CONSTRAINS", "ECOG performance status", 1)}),
    ("exclusion", "Active or untreated brain metastases", {("EXCLUDES_STATE", "Brain metastases", "active")}),
    ("exclusion", "Symptomatic CNS metastases; patients with treated, stable brain metastases are eligible", {("EXCLUDES_STATE", "Brain metastases", "active")}),
    ("exclusion", "Known brain metastases", {("EXCLUDES_STATE", "Brain metastases", "any")}),
    ("inclusion", "At least one measurable lesion per RECIST 1.1", {("REQUIRES_STATE", "Measurable disease (RECIST)", "yes")}),
    ("inclusion", "Measurable disease per RECIST v1.1", {("REQUIRES_STATE", "Measurable disease (RECIST)", "yes")}),
    ("inclusion", "Patients must not have more than 2 prior lines of therapy.", set()),  # 'not' in inclusion -> handled as max below
    ("inclusion", "No more than 3 prior lines of systemic therapy", {("CONSTRAINS", "Prior lines of therapy", 3)}),
    ("inclusion", "Received at least 2 lines of systemic therapy for metastatic disease", {("CONSTRAINS", "Prior lines of therapy", 2)}),
    ("exclusion", "The patient has received more than 1 line of systemic therapy (any type) in the metastatic setting.", {("CONSTRAINS", "Prior lines of therapy", 1)}),
    ("inclusion", "Histologically confirmed HER2-positive breast cancer", {("REQUIRES_BIOMARKER", "HER2", "positive")}),
    ("inclusion", "HER2-negative status according to ASCO/CAP criteria", {("REQUIRES_BIOMARKER", "HER2", "negative")}),
    ("inclusion", "HER2-low breast cancer (IHC 1+ or IHC 2+/ISH-)", {("REQUIRES_BIOMARKER", "HER2", "low")}),
    ("inclusion", "Triple negative breast cancer", {("REQUIRES_BIOMARKER", "HER2", "negative"), ("REQUIRES_BIOMARKER", "Hormone receptor (ER/PR)", "negative")}),
    ("inclusion", "Presence of activating EGFR mutation (exon 19 deletion or L858R).", {("REQUIRES_BIOMARKER", "EGFR mutation", "positive")}),
    ("inclusion", "Confirmed negative for driver genes (including EGFR mutation, ALK fusion, ROS1 fusion)", {("REQUIRES_BIOMARKER", "EGFR mutation", "negative"), ("REQUIRES_BIOMARKER", "ALK rearrangement", "negative"), ("REQUIRES_BIOMARKER", "ROS1 rearrangement", "negative")}),
    ("exclusion", "Known EGFR mutation or ALK rearrangement", {("EXCLUDES_BIOMARKER", "EGFR mutation", "positive"), ("EXCLUDES_BIOMARKER", "ALK rearrangement", "positive")}),
    ("inclusion", "Tumor harbors KRAS G12C mutation", {("REQUIRES_BIOMARKER", "KRAS G12C", "positive")}),
    ("inclusion", "PD-L1 TPS ≥ 50%", {("REQUIRES_BIOMARKER", "PD-L1 expression", "positive")}),
    ("inclusion", "Germline BRCA1/2 mutation", {("REQUIRES_BIOMARKER", "BRCA1/2 mutation", "positive")}),
    ("inclusion", "Histologically confirmed metastatic breast cancer", {("REQUIRES_STATE", "Disease setting", "metastatic")}),
    ("inclusion", "Stage II-III operable breast cancer", {("REQUIRES_STATE", "Disease setting", "early")}),
    # gold-set regressions (eval/gold_criteria.jsonl)
    ("inclusion", "Histologically or cytologically confirmed HR - positive, HER2 - negative advanced breast cancer.",
     {("REQUIRES_BIOMARKER", "HER2", "negative"), ("REQUIRES_BIOMARKER", "Hormone receptor (ER/PR)", "positive"), ("REQUIRES_STATE", "Disease setting", "metastatic")}),
    ("inclusion", "ER-, PR- and HER2- metastatic breast cancer",
     {("REQUIRES_BIOMARKER", "HER2", "negative"), ("REQUIRES_BIOMARKER", "Hormone receptor (ER/PR)", "negative"), ("REQUIRES_STATE", "Disease setting", "metastatic")}),
    ("exclusion", "Patients with EGFR+, ALK+, ROS1+ disease or any other genetic alteration that would result in a TKI based first line treatment (i.e. first line treatment not being chemoimmuno- or immunotherapy)",
     {("EXCLUDES_BIOMARKER", "EGFR mutation", "positive"), ("EXCLUDES_BIOMARKER", "ALK rearrangement", "positive"), ("EXCLUDES_BIOMARKER", "ROS1 rearrangement", "positive")}),
]
LOW = [  # qualifiers: must never be able to exclude
    ("exclusion", "Severe hypersensitivity reaction to prior anti-PD-1 therapy"),
    ("exclusion", "Prior trastuzumab is allowed if completed more than 6 months before enrollment"),
    ("exclusion", "Prior treatment with a CDK4/6 inhibitor within 12 months"),
    ("exclusion", "Inability to swallow or absorb osimertinib"),
    ("exclusion", "Treatment with tamoxifen in the adjuvant setting"),
    ("exclusion", "Patients currently receiving fulvestrant"),
    ("inclusion", "Participants with known deleterious BRCA mutations who achieved a response to platinum-based chemotherapy must have been treated with a PARP inhibitor as maintenance"),
    ("inclusion", "Participants with PSOC must have progressed on platinum-based therapy"),
    ("inclusion", "Participants with known or suspected deleterious germline or somatic BRCA mutations (as determined by Food and Drug Administration [FDA]-approved test in a Clinical Laboratory Improvement Amendments [CLIA]-certified laboratory; or locally approved equivalent) and who achieved a complete or partial response to platinum-based chemotherapy must have been treated with a poly ADP-ribose polymerase (PARP) inhibitor as maintenance treatment."),
    ("inclusion", "Stage IV NSCLC OR"),  # fragment of an alternative list
    ("inclusion", "triple negative (ER<10%, PR<10% and HER2 negative), or"),
    ("inclusion", "Progressed after at least one prior standard regimen (including, but not limited to: chemotherapy, sacituzumab govitecan, trastuzumab deruxtecan)."),
    ("exclusion", "Previously treated with any EGFR TKI other than lazertinib"),
    ("inclusion", "Cohort B: must have received prior platinum-based chemotherapy"),
    ("inclusion", "For ovarian cancer: must have progressed after platinum"),
    ("inclusion", "Patients with HR-positive or HER2-negative solid tumors"),
    ("inclusion", "Progression after at least two prior lines of endocrine therapy"),
    ("inclusion", "ECOG 0-1 (Karnofsky ≥ 70% for patients over 70)"),
]
NONE = [  # must produce no rule at all
    ("exclusion", "Major surgery within 2 weeks before first dose"),
    ("inclusion", "Adequate organ function"),
    ("exclusion", "Pregnant or breastfeeding"),
    ("inclusion", "Documented hormone receptor (HR) status."),
    ("inclusion", "Patients with brain metastases are eligible"),
    ("inclusion", "Measurable or evaluable disease per RECIST 1.1"),
    ("inclusion", "Only NMPA-approved tests for ALK fusions are acceptable."),
    ("inclusion", "Patients with EGFR or ALK positive disease"),
    ("exclusion", "Biopsy of brain lesion within 4 weeks"),
    ("inclusion", "Willing to provide tumor tissue"),
    ("inclusion", "AST ≤ 2.5 × ULN, or ≤ 5 × ULN in patients with liver metastases"),
    ("inclusion", "Women aged 18 years or older"),
]


def _keyset(rules):
    out = set()
    for r in rules:
        if r.confidence < 0.8:
            continue
        p = r.props
        extra = p.get("status") or p.get("value") or (p.get("max") if p.get("max") is not None else p.get("min"))
        out.add((r.rel, r.key) if r.rel.endswith("_PRIOR") else (r.rel, r.key, extra))
    return out


@pytest.mark.parametrize("section,text,expected", HI, ids=[c[1][:50] for c in HI])
def test_high_confidence(section, text, expected):
    got = _keyset(extract(section, text))
    assert expected <= got if expected else True, got


@pytest.mark.parametrize("section,text", LOW, ids=[c[1][:50] for c in LOW])
def test_qualified_never_excludes(section, text):
    rules = extract(section, text)
    assert all(r.confidence < 0.8 for r in rules), [(r.rel, r.key, r.confidence) for r in rules]


@pytest.mark.parametrize("section,text", NONE, ids=[c[1][:50] for c in NONE])
def test_no_rule(section, text):
    rules = [r for r in extract(section, text) if r.confidence >= 0.8]
    assert rules == [], [(r.rel, r.key, r.props) for r in rules]


@pytest.mark.parametrize("s,v", [("18 Years", 18.0), ("6 Months", 0.5), ("2 Weeks", 0.038), (None, None), ("N/A", None)])
def test_parse_age(s, v):
    assert parse_age(s) == v


def test_split_keeps_sections_and_text():
    text = ("Inclusion Criteria:\n\n* Age ≥ 18\n* ECOG 0-1\n  continued line\n\nExclusion Criteria:\n\n1. Prior T-DM1\n2. Active brain metastases\n"
            "\nCohort-specific inclusion criteria:\n* HER2-low")
    b = split_criteria(text)
    assert [x["section"] for x in b] == ["inclusion", "inclusion", "exclusion", "exclusion", "inclusion"]
    assert b[1]["text"] == "ECOG 0-1 continued line"
    for word in ["Age", "ECOG", "continued", "T-DM1", "brain", "HER2-low"]:
        assert any(word in x["text"] for x in b)
