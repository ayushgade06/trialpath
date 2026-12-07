"""Rule-based extraction of 7 criterion types from eligibility bullets (extractor = 'rules-v1').

Each rule returns edges (rel_type, target_label, target_key, props) plus a confidence and the matched phrase.
Only confidence >= 0.8 may ever produce VIOLATED at match time; qualifiers ("unless", "except", "within N months",
"allowed", ...) cap confidence at 0.6 so they can only make a criterion UNKNOWN.
"""
import csv, functools, pathlib, re
from dataclasses import dataclass, field

LEX = pathlib.Path(__file__).parent / "lexicon"
EXTRACTOR = "rules-v2"
ECOG, BRAIN, MEASURABLE, LINES = ("ECOG performance status", "Brain metastases", "Measurable disease (RECIST)",
                                  "Prior lines of therapy")
SETTING = "Disease setting"
CONCEPTS = {ECOG: "int", BRAIN: "enum", MEASURABLE: "bool", LINES: "int", SETTING: "enum"}

QUALIFIER = re.compile(
    r"\b(unless|except|exception|allowed|permitted|eligible|acceptable|may (?:have|be|receive)|can be|provided|"
    r"within (?:the )?(?:last |past |previous )?\d+|in the (?:last|past) \d+|\d+ (?:days?|weeks?|months?|years?) (?:prior|before|of)|"
    r"only if|if (?:the|they|patients?)|as long as|may enrol\w*|currently|other than|inability|unable|absorb\w*|swallow\w*|tolerat\w*|concurrent|concomitant|ongoing)\b|"
    r"\b(?:discontinu|intoleran|toxicit|hypersensitiv|allerg|contraindicat|adjuvant|neoadjuvant|curative|early[- ]stage|"
    r"months? (?:from|after|since)|weeks? (?:from|after|since))", re.I)

# a rule inside a bullet about a sub-cohort or a different cancer applies only to some participants -> cap confidence
COHORT = re.compile(r"\b(cohorts?\s*\d*|part \w{1,3}\b|arms? [a-z0-9]\b|dose[- ]escalation|dose[- ]expansion|ovarian|gastric|prostate|"
                    r"colorectal|melanoma|esophag\w*|endometri\w*|pancrea\w*|urothelial|bladder|head and neck|cervical|"
                    r"small[- ]cell lung|sclc|mesothelioma|renal|hepatocellular|lymphoma|leuk\w*|psoc|prroc|platinum[- ](?:sensitive|resistant))\b|"
                    r"^\s*(?:\(?\w\)\s*)?[\w+/ -]{2,40}:\s|"
                    r"^\s*(?:for|in)\s+(?:patients|participants|subjects|the|\w+[- ]?(?:positive|negative|mutant))\b|:\s*$|"
                    # conditional subgroup rule: "Participants with X ... must have received Y" binds only that subgroup
                    r"^\s*(?:participants|patients|subjects)\s+with\b[^.]{0,500}?\b(?:must|should)\s+(?:have\s+)?(?:been|received|had|progressed)\b", re.I)


@dataclass
class Rule:
    kind: str  # one of the 7 types
    rel: str  # relationship type from Criterion
    label: str  # target label
    key: str  # target key
    props: dict = field(default_factory=dict)
    confidence: float = 0.9
    match: str = ""


@functools.cache
def lexicon():
    drugs, classes, aliases = {}, set(), {}
    for r in csv.DictReader(open(LEX / "drugs.csv", encoding="utf-8")):
        drugs[r["name"]] = r
        for term in [r["name"], *filter(None, r["synonyms"].split("|"))]:
            aliases[term.lower()] = ("Drug", r["name"])
    for r in csv.DictReader(open(LEX / "drug_classes.csv", encoding="utf-8")):
        classes.add(r["name"])
    for r in csv.DictReader(open(LEX / "class_aliases.csv", encoding="utf-8")):
        aliases[r["alias"].lower()] = ("DrugClass", r["class"])
    # longest alias first so "trastuzumab deruxtecan" wins over "trastuzumab"
    alts = sorted(aliases, key=len, reverse=True)
    pattern = re.compile(r"(?<![\w-])(" + "|".join(re.escape(a) for a in alts) + r")(?:e?s)?(?![\w])", re.I)  # plurals: "inhibitors", "taxanes"
    return drugs, classes, aliases, pattern


def therapy_hits(text: str) -> list[tuple[str, str, str]]:
    """Return [(label, key, matched_text)] for drug/class mentions, de-duplicated, without overlaps."""
    _, _, aliases, pattern = lexicon()
    seen, out, prev_end = set(), [], -100
    for m in pattern.finditer(text):
        label, key = aliases[m.group(1).lower()]
        # "topoisomerase 1 inhibitor-based antibody drug conjugate": a generic class right after a specific term is a
        # modifier of that term, not a second exclusion
        if label == "DrugClass" and key in GENERIC_CLASSES and m.start() - prev_end <= 8:
            prev_end = m.end()
            continue
        prev_end = m.end()
        if (label, key) not in seen:
            seen.add((label, key))
            out.append((label, key, m.group(1)))
    return out


GENERIC_CLASSES = {"Antibody-drug conjugate", "Immune checkpoint inhibitor", "Chemotherapy", "Targeted therapy"}


_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "0": 0}
_N = r"(\d|one|two|three|four|five|six)"

PRIOR_EXCL = re.compile(r"\b(prior|previous(?:ly)?|received|treated with|treatment with|exposure to|exposed to|therapy with|progress(?:ed|ion) on)\b", re.I)
NEG_INCL = re.compile(r"\b(no prior|no previous|not (?:have )?(?:been )?(?:previously )?(?:received|treated)|never (?:received|been treated)|naive|naïve|without prior|have not received|must not have)\b", re.I)
REQ_INCL = re.compile(r"\b(must have (?:received|been treated|progressed)|progress(?:ed|ion) (?:on|after|following|during)|previously treated with|"
                      r"after (?:failure of|treatment with)|refractory to|resistant to|failed|prior treatment with|received (?:at least|prior))\b", re.I)


def prior_therapy(section: str, text: str) -> list[Rule]:
    hits = therapy_hits(text)
    if not hits:
        return []
    qualified = bool(QUALIFIER.search(text))
    if section == "exclusion" and PRIOR_EXCL.search(text) or section == "inclusion" and NEG_INCL.search(text):
        conf = 0.6 if qualified else 0.9
        return [Rule("PRIOR_THERAPY_EXCLUSION", "EXCLUDES_PRIOR", lab, key, {}, conf, m) for lab, key, m in hits]
    if section == "inclusion" and REQ_INCL.search(text):
        conf = 0.6 if qualified or re.search(r"\bor\b.*\b(other|any)\b", text, re.I) else 0.85
        return [Rule("PRIOR_THERAPY_REQUIRED", "REQUIRES_PRIOR", lab, key, {"any_of": True}, conf, m) for lab, key, m in hits]
    return []


ECOG_RE = re.compile(r"(?:ecog|eastern cooperative oncology group|\bps\b|performance status)", re.I)
ECOG_RANGE = re.compile(r"\b([0-4])\s*(?:-|–|—|to|or|and|/|,)\s*([0-4])(?:\s*(?:,|or)\s*([0-4]))?\b")
ECOG_LE = re.compile(r"(?:≤|<=|=<|less than or equal to|of no more than|not (?:greater|more) than|no greater than|maximum of|up to)\s*([0-4])\b", re.I)
ECOG_LT = re.compile(r"(?:<|less than)\s*([1-4])\b", re.I)
ECOG_GE = re.compile(r"(?:≥|>=|greater than or equal to|of at least)\s*([1-4])\b|(?:>|greater than)\s*([0-3])\b", re.I)


def ecog(section: str, text: str) -> list[Rule]:
    if not re.search(r"ecog|eastern cooperative", text, re.I):
        return []
    tail = text[ECOG_RE.search(text).start():][:120]
    mx = None
    if section == "inclusion":
        if m := ECOG_LE.search(tail):
            mx = int(m.group(1))
        elif m := ECOG_LT.search(tail):
            mx = int(m.group(1)) - 1
        elif m := ECOG_RANGE.search(tail):
            mx = max(int(g) for g in m.groups() if g is not None)
        elif m := re.search(r"(?:status|ps|score)\s*(?:of\s*)?(?:=\s*)?([0-2])\b(?!\s*(?:-|to|or|months?|weeks?|days?|%))", tail, re.I):
            mx = int(m.group(1))
    elif m := ECOG_GE.search(tail):
        mx = int(m.group(1)) - 1 if m.group(1) else int(m.group(2))
    if mx is None:
        return []
    conf = 0.6 if re.search(r"karnofsky|kps|unless|except|for (?:patients|participants) (?:aged|over|with)|cohort|part [a-z0-9]|arm", text, re.I) else 0.9
    return [Rule("ECOG", "CONSTRAINS", "Concept", ECOG, {"max": mx}, conf, tail[:40])]


BRAIN_RE = re.compile(r"\b(brain|cns|central nervous system|intracranial|cerebral)\s+(?:metasta\w*|lesions?|disease|involvement|mets)\b|\bbrain mets\b", re.I)
ACTIVE_RE = re.compile(r"\b(untreated|active|symptomatic|progressive|progressing|unstable|uncontrolled|requir\w* (?:steroids|corticosteroids|treatment)|not (?:controlled|stable))\b", re.I)


def brain_mets(section: str, text: str) -> list[Rule]:
    m = BRAIN_RE.search(text)
    if not m:
        return []
    if section == "exclusion":
        if re.search(r"surgery|biopsy|radiotherapy to|primary (?:brain|cns)|history of (?:stroke|seizure)", text, re.I) and not re.search(r"metasta", text, re.I):
            return []
        if ACTIVE_RE.search(text) or re.search(r"\b(unless|except|stable|treated|asymptomatic)\b", text, re.I):
            return [Rule("BRAIN_METS", "EXCLUDES_STATE", "Concept", BRAIN, {"value": "active"}, 0.9, m.group(0))]
        if re.search(r"\b(known|presence of|has|have|with|history of|any)\b", text, re.I):
            return [Rule("BRAIN_METS", "EXCLUDES_STATE", "Concept", BRAIN, {"value": "any"}, 0.85, m.group(0))]
    return []


def measurable(section: str, text: str) -> list[Rule]:
    if section != "inclusion" or not re.search(r"\bmeasurable\b", text, re.I):
        return []
    if re.search(r"non-?measurable|or (?:non-?measurable|evaluable)|evaluable|not required|bone[- ]only", text, re.I):
        return []
    m = re.search(r"(?:at least one |≥ ?1 )?measurable (?:disease|lesions?|tumou?rs?)", text, re.I)
    if not m:
        return []
    conf = 0.6 if re.search(r"\b(cohort|part|arm|phase 1b|dose escalation|only)\b", text, re.I) else 0.9
    return [Rule("MEASURABLE_DISEASE", "REQUIRES_STATE", "Concept", MEASURABLE, {"value": "yes"}, conf, m.group(0))]


LINES_MAX = re.compile(r"(?:no more than|not more than|not exceed|up to|at most|maximum of|a maximum of|≤|<=|fewer than|less than|<)\s*" + _N + r"\s+(?:\(\d\)\s+)?(?:prior\s+|previous\s+)?(?:systemic\s+)?(?:lines?|regimens?)", re.I)
LINES_MIN = re.compile(r"(?:at least|≥|>=|minimum of|a minimum of)\s*" + _N + r"\s*(?:\(\d\)\s+)?(?:prior\s+|previous\s+)?(?:systemic\s+)?(?:lines?|regimens?)", re.I)
LINES_RANGE = re.compile(_N + r"\s*(?:-|–|to)\s*" + _N + r"\s+(?:prior\s+|previous\s+)?(?:systemic\s+)?(?:lines?|regimens?)", re.I)
LINES_EXCL = re.compile(r"(?:more than|>|greater than)\s*" + _N + r"\s+(?:prior\s+|previous\s+)?(?:systemic\s+)?(?:lines?|regimens?)", re.I)


def lines(section: str, text: str) -> list[Rule]:
    if not re.search(r"\b(lines?|regimens?)\b", text, re.I):
        return []
    props, m = {}, None
    if section == "inclusion":
        if m := LINES_RANGE.search(text):
            props = {"min": _NUM[m.group(1).lower()], "max": _NUM[m.group(2).lower()]}
        else:
            if (mm := LINES_MAX.search(text)):
                m = mm
                n = _NUM[mm.group(1).lower()]
                props["max"] = n - 1 if re.match(r"(fewer|less|<)", mm.group(0), re.I) else n
            if (mn := LINES_MIN.search(text)):
                m = m or mn
                props["min"] = _NUM[mn.group(1).lower()]
    elif m := LINES_EXCL.search(text):
        props = {"max": _NUM[m.group(1).lower()]}
    if not props:
        return []
    # lines of a specific therapy type (e.g. "lines of endocrine therapy") are narrower than total lines -> UNKNOWN at most
    specific = re.search(r"(?:lines?|regimens?) of (?!systemic|therapy|treatment|anti-?cancer)|endocrine|chemotherapy|hormonal|anti-?her2|tki|cytotoxic|in the (?:adjuvant|neoadjuvant)", text, re.I) or therapy_hits(text)
    conf = 0.6 if specific or QUALIFIER.search(text) else 0.85
    return [Rule("LINES_OF_THERAPY", "CONSTRAINS", "Concept", LINES, props, conf, m.group(0))]


# -- biomarkers ---------------------------------------------------------------------------------------------------
POS = r"(?:positive|\+|pos\b|overexpress\w*|amplif\w*|mutat\w*|mutant|rearrange\w*|fusion|altered|alteration)"
# a bare dash means negative ("ER-"), unless it separates the name from a positive word ("HR - positive")
NEG = r"(?:negative|-(?!\w|\s*(?:positive|pos\b|\+))|neg\b|wild[- ]type|wt\b|non-?mutant)"


def _status(text: str, name: str) -> str | None:
    """Status of a biomarker mentioned in text: 'positive' | 'negative' | 'low' | None (ambiguous or absent)."""
    found = set()
    for m in re.finditer(name, text, re.I):
        after = text[m.end():m.end() + 40]
        before = text[max(0, m.start() - 25):m.start()]
        if re.match(r"\s*[- ]?low\b", after, re.I):
            found.add("low")
            continue
        if re.match(r"\s*[-/ ]?(?:\(\w+\)\s*)?status\b", after, re.I) or re.search(r"\b(tests?|testing|assays?) for\s+$", before, re.I):
            continue
        # first polarity word within two words after the mention wins ("ALK rearrangement negative" -> negative)
        pol = re.match(r"\s*[-/ ]?\s*(?:\(\w+\)\s*)?(?:[\w/]+\s+){0,2}?(?:(" + NEG + r")|(" + POS + r"))", after, re.I)
        if re.search(r"\b(no|without|negative for|absence of)\s+(?:known\s+|documented\s+|sensitizing\s+)?(?:\w+\s+){0,2}$", before, re.I):
            found.add("negative")
        elif pol:
            found.add("negative" if pol.group(1) else "positive")
        elif re.search(r"(positive|activating|sensitizing|sensitising|harbou?r(?:ing|s)?)\s+(?:\w+\s+){0,1}$", before, re.I):
            found.add("positive")
    return found.pop() if len(found) == 1 else None


BIOMARKERS = {  # biomarker node name -> regex for a mention
    "HER2": r"\b(?:her2|her-2|erbb2|her2/neu)(?!-?(?:directed|targeted|targeting)\b)(?![\w-]*\s*(?:therapy|adc|tki|inhibitor|antibod|mutation|mutant|exon|ex20|insertion))",
    "Hormone receptor (ER/PR)": r"\b(?:hormone[- ]receptor|hr(?=[\s+-])|er(?=[\s+-])(?!\s*/\s*pr\b)|estrogen[- ]receptor|er/pr|er and/or pr)",
    "EGFR mutation": r"\begfr\b(?![- ]?(?:tki|tyrosine|inhibitor|-?targeted|directed|exon ?20|ex20))",
    "ALK rearrangement": r"\balk\b(?![- ]?(?:tki|inhibitor|-?targeted))",
    "ROS1 rearrangement": r"\bros1\b(?![- ]?(?:tki|inhibitor))",
    "KRAS G12C": r"\bkras[- ]?g12c\b",
    "BRCA1/2 mutation": r"\b(?:g?brca(?:1|2|1/2)?)\b",
    "PIK3CA mutation": r"\bpik3ca\b",
    "ESR1 mutation": r"\besr1\b",
}
DRIVERS = {"EGFR mutation", "ALK rearrangement", "ROS1 rearrangement", "KRAS G12C"}
OTHER_DRIVER = re.compile(r"\b(braf|met(?:ex14| exon| amplification)|ret|ntrk|kras(?![- ]?g12c))\b", re.I)


def biomarkers(section: str, text: str) -> list[Rule]:
    out = []
    if re.search(r"triple[- ]negative|\btnbc\b", text, re.I) and section == "inclusion":
        out.append(Rule("BIOMARKER", "REQUIRES_BIOMARKER", "Biomarker", "HER2", {"status": "negative"}, 0.9, "triple-negative"))
        out.append(Rule("BIOMARKER", "REQUIRES_BIOMARKER", "Biomarker", "Hormone receptor (ER/PR)", {"status": "negative"}, 0.9, "triple-negative"))
        return out
    rel = "REQUIRES_BIOMARKER" if section == "inclusion" else "EXCLUDES_BIOMARKER"
    mentions = {n: m for n, rx in BIOMARKERS.items() if (m := re.search(rx, text, re.I))}
    drivers = [n for n in mentions if n in DRIVERS]
    if drivers and len(drivers) + len(OTHER_DRIVER.findall(text)) >= 2:
        # a driver-gene list ("negative for EGFR, ALK, ROS1"; "known EGFR mutation or ALK rearrangement"): one polarity for all
        # look for negation around the list itself, not anywhere in the sentence ("...not being chemoimmunotherapy")
        spans = [mentions[n].span() for n in drivers]
        near = text[max(0, min(a for a, _ in spans) - 40):max(b for _, b in spans) + 40]
        if re.search(r"\b(negative|wild[- ]type|no|not|without|absence|lack)\b", near, re.I):
            st = "negative"
        elif section == "exclusion" and re.search(POS + r"|\bknown\b|presence|harbou?r", text, re.I):
            st = "positive"
        else:  # inclusion "EGFR or ALK positive" is an OR across biomarkers: not representable -> leave unstructured
            st = None
        if st:
            out += [Rule("BIOMARKER", rel, "Biomarker", n, {"status": st}, 0.85, mentions[n].group(0)) for n in drivers]
        mentions = {n: m for n, m in mentions.items() if n not in DRIVERS}
    qualified = bool(re.search(r"\b(either|unknown|regardless|irrespective|any (?:her2|hr|status))\b|"
                               r"\b(?:and/)?or\s+(?:her2|hr|er|pr|egfr|alk|hormone)\b",
                               text, re.I))
    for name, m in mentions.items():
        if st := _status(text, BIOMARKERS[name]):
            out.append(Rule("BIOMARKER", rel, "Biomarker", name, {"status": st}, 0.6 if qualified else 0.9, m.group(0)))
    if section == "inclusion" and (m := re.search(r"pd-?l1[^.;]{0,50}?(?:≥|>=|>|at least|greater than or equal to)\s*(\d{1,2})\s*%", text, re.I)):
        conf = 0.6 if re.search(r"\bcps\b|combined positive", text, re.I) else 0.9
        out.append(Rule("BIOMARKER", "REQUIRES_BIOMARKER", "Biomarker", "PD-L1 expression", {"status": "positive", "threshold": int(m.group(1))}, conf, m.group(0)))
    return out


METASTATIC = re.compile(r"\b(metastatic|stage iv|stage 4|advanced(?! age)|unresectable|recurrent|inoperable|mbc|abc)\b", re.I)
EARLY = re.compile(r"\b(early[- ]stage|early breast|stage (?:i{1,3}|[123])[abc]?\b(?!\s*(?:-|–|to|or)\s*(?:iv|4))|operable|"
                   r"resectable|non-?metastatic|neoadjuvant|adjuvant|curative|no evidence of (?:distant )?metasta\w*|m0)\b", re.I)


def setting(section: str, text: str) -> list[Rule]:
    """Disease setting from diagnosis-type inclusion bullets: 'metastatic' (advanced/unresectable/stage IV) or 'early'."""
    if section != "inclusion" or not re.search(r"\b(cancer|carcinoma|tumou?r|disease|nsclc|neoplasm|malignan\w*|bc)\b", text, re.I):
        return []
    if re.search(r"\b(prior|previous|received|setting|progress\w*|relapse\w*|treated|therapy|treatment)\b", text, re.I):
        return []  # bullets about treatment history mention settings without defining the patient's stage
    if re.search(r"\b(uln|upper limit|aminotransferase|bilirubin|creatinine|neutrophil|platelet|ha?emoglobin|(?:liver|bone|brain|cns) metasta\w*)", text, re.I):
        return []  # lab / organ-function bullets
    met, early = METASTATIC.search(text), EARLY.search(text)
    if met and not early and not re.search(r"locally advanced(?!\s*(?:or|and/or|/)\s*metasta)", text, re.I):
        return [Rule("DISEASE_SETTING", "REQUIRES_STATE", "Concept", SETTING, {"value": "metastatic"}, 0.85, met.group(0))]
    if early and not met:
        return [Rule("DISEASE_SETTING", "REQUIRES_STATE", "Concept", SETTING, {"value": "early"}, 0.85, early.group(0))]
    return []


EXTRACTORS = [prior_therapy, ecog, brain_mets, measurable, lines, biomarkers, setting]


def extract(section: str, text: str) -> list[Rule]:
    rules = []
    for f in EXTRACTORS:
        rules += f(section, text)
    for r in rules:
        if COHORT.search(text) or FRAGMENT.search(text) or (r.rel == "REQUIRES_PRIOR" and EXAMPLES.search(text)):
            r.confidence = min(r.confidence, 0.6)
    return rules


FRAGMENT = re.compile(r"\b(?:or|and/or)\s*[,;:]?\s*$", re.I)  # one alternative of a list split across bullets
EXAMPLES = re.compile(r"\b(?:including|such as|e\.g\.|for example|for instance)", re.I)  # drugs named as examples


if __name__ == "__main__":
    import json, collections, sys
    d = json.load(open("build/normalized.json", encoding="utf-8"))
    kinds, trials_excl = collections.Counter(), set()
    for c in d["criteria"]:
        for r in extract(c["kind"], c["text"]):
            kinds[(r.kind, r.confidence >= 0.8)] += 1
            if c["kind"] == "exclusion":
                trials_excl.add(c["nct_id"])
    for k, v in sorted(kinds.items()):
        print(k, v)
    print("trials with >=1 structured exclusion-capable rule:", len(trials_excl), "/", len(d["trials"]))
