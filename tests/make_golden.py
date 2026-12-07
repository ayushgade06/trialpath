"""Write tests/golden/<persona>.json from the Python matcher over the .rl; the web parity test must reproduce them in WASM."""
import json, pathlib
from trialpath.matcher import Matcher

ROOT = pathlib.Path(__file__).resolve().parent.parent
m = Matcher()
for f in sorted((ROOT / "profiles").glob("*.json")):
    r = m.match(json.loads(f.read_text()))
    out = {"funnel": r["funnel"], "verdicts": {t.nct_id: t.verdict for t in r["results"]},
           "questions": [[q["concept"], q["decides"]] for q in r["questions"]]}
    (ROOT / "tests" / "golden" / f.name).write_text(json.dumps(out, indent=0, sort_keys=True))
    print(f.stem, r["funnel"])
