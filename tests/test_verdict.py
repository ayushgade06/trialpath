import json, pathlib
import pytest
from trialpath.verdict import criterion_outcome, trial_verdict

V = json.loads((pathlib.Path(__file__).parent / "vectors/verdict_cases.json").read_text())


@pytest.mark.parametrize("case", V["criteria"], ids=lambda c: c["name"])
def test_criterion(case):
    assert criterion_outcome(case["rows"])[0] == case["expected"]


@pytest.mark.parametrize("case", V["verdicts"], ids=lambda c: ",".join(c["outcomes"]) or "empty")
def test_verdict(case):
    assert trial_verdict(case["outcomes"], case["fit"]) == case["expected"]
