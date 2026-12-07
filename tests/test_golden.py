"""The committed golden files must match the current store + matcher (regenerate with `python tests/make_golden.py`)."""
import json, pathlib
import pytest
from trialpath.matcher import Matcher

ROOT = pathlib.Path(__file__).resolve().parent.parent
PERSONAS = sorted((ROOT / "profiles").glob("*.json"))


@pytest.fixture(scope="module")
def matcher():
    return Matcher()


@pytest.mark.parametrize("profile", PERSONAS, ids=lambda p: p.stem)
def test_golden(matcher, profile):
    gold = json.loads((ROOT / "tests" / "golden" / profile.name).read_text())
    r = matcher.match(json.loads(profile.read_text()))
    assert r["funnel"] == gold["funnel"]
    assert {t.nct_id: t.verdict for t in r["results"]} == gold["verdicts"]
