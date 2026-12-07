"""trialpath CLI over the committed Relate store (data/trialpath.rl). Exit codes: 0 ok, 1 runtime error, 2 bad input."""
import json, pathlib, sys
import typer
from rich.console import Console
from rich.table import Table
from rich.text import Text
from trialpath.matcher import DISCLAIMER, Matcher, ProfileError, as_json
from trialpath.store import ROOT, Store, manifest

app = typer.Typer(add_completion=False, no_args_is_help=True, help="TrialPath: graph-explained clinical-trial eligibility, on Relate.")
con = Console()
ICON = {"LIKELY_ELIGIBLE": ("✓ Likely eligible", "green"), "NEEDS_INFO": ("? Needs info", "yellow"), "EXCLUDED": ("✕ Excluded", "red"),
        "SATISFIED": ("✓", "green"), "UNKNOWN": ("?", "yellow"), "VIOLATED": ("✕", "red")}
ProfileOpt = typer.Option(ROOT / "profiles" / "meera_mom.json", "--profile", "-p", help="Profile JSON (see schemas/profile.schema.json)")


def _load(path: pathlib.Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        con.print(f"[red]cannot read profile {path}: {e}")
        raise typer.Exit(2)


def _fail(e: Exception, code: int):
    con.print(f"[red]{e}")
    raise typer.Exit(code)


def _path(rule: dict) -> str:
    if rule.get("path"):
        return " → ".join(rule["path"][:-1]) + " ← " + rule["path"][-1]
    p = rule["params"]
    if rule["rule"] == "REQUIRES_PRIOR":
        return f"trial requires prior {rule['target']}; no drug on the profile reaches it in the drug-class graph"
    if rule["rule"] == "EXCLUDES_PRIOR":
        return f"trial excludes prior {rule['target']}; no drug on the profile reaches it"
    want = p.get("status") or p.get("value") or " ".join(f"{k} {p[k]}" for k in ("min", "max") if p.get(k) is not None)
    have = (rule.get("fact") or {}).get("status") or (rule.get("fact") or {}).get("value")
    return f"{rule['target']}: trial {rule['rule'].split('_')[0].lower()} {want}; patient: {'unknown' if have is None else have}"


@app.command()
def match(profile: pathlib.Path = ProfileOpt, limit: int = 10, json_out: bool = typer.Option(False, "--json")):
    """Rank trials for a profile into Likely eligible / Needs info / Excluded."""
    try:
        r = Matcher().match(_load(profile))
    except ProfileError as e:
        _fail(e, 2)
    if json_out:
        out = {"funnel": r["funnel"], "questions": r["questions"], "results": r["results"][:limit],
               "snapshot_date": manifest().get("snapshot_date"), "disclaimer": DISCLAIMER}
        print(json.dumps(out, default=as_json, ensure_ascii=False, indent=1))
        return
    f = r["funnel"]
    con.print(f"[bold]{f['studied']}[/] trials study this condition → [bold]{f['nearby']}[/] within range → "
              f"[green]{f['LIKELY_ELIGIBLE']} likely eligible[/] · [yellow]{f['NEEDS_INFO']} need info[/] · [red]{f['EXCLUDED']} excluded[/]")
    for verdict in ("LIKELY_ELIGIBLE", "NEEDS_INFO", "EXCLUDED"):
        rows = [t for t in r["results"] if t.verdict == verdict][:limit]
        if not rows:
            continue
        label, color = ICON[verdict]
        tb = Table(title=Text(label, style=f"bold {color}"), title_justify="left", show_lines=False, expand=True)
        tb.add_column("NCT", no_wrap=True); tb.add_column("Trial"); tb.add_column("km", justify="right"); tb.add_column("✓/?/✕", no_wrap=True)
        tb.add_column("Why" if verdict == "EXCLUDED" else "Phase")
        for t in rows:
            why = t.reasons[0][:90] if verdict == "EXCLUDED" else t.phase
            tb.add_row(t.nct_id, t.title[:70], "–" if t.km is None else f"{t.km:.0f}", f"{t.satisfied}/{t.unknown}/{t.violated}", why)
        con.print(tb)
    _print_questions(r["questions"])
    con.print(f"[dim]{DISCLAIMER}")


def _print_questions(qs):
    if qs:
        con.print("[bold]Questions to ask your oncologist[/] (ranked by how many undecided trials each answer decides):")
        for q in qs:
            con.print(f"  • {q['concept']} — decides [bold]{q['decides']}[/] trials (e.g. {', '.join(q['examples'][:3])})")


@app.command()
def explain(nct_id: str, profile: pathlib.Path = ProfileOpt, json_out: bool = typer.Option(False, "--json")):
    """Criterion-by-criterion explanation of one trial, with the graph path behind each verdict."""
    try:
        r = Matcher().explain(nct_id.upper(), _load(profile))
    except ProfileError as e:
        _fail(e, 2)
    except LookupError as e:
        _fail(e, 1)
    if json_out:
        print(json.dumps({**r, "snapshot_date": manifest().get("snapshot_date"), "disclaimer": DISCLAIMER}, default=as_json, ensure_ascii=False, indent=1))
        return
    t, res = r["trial"], r["result"]
    label, color = ICON[res.verdict]
    con.print(f"[bold]{t['nct_id']}[/] {t['title']}\n[{color}]{label}[/]  ·  {t['phase']}  ·  {t['url']}")
    for c in sorted(res.criteria, key=lambda c: (c.outcome != "VIOLATED", c.outcome != "UNKNOWN", c.crit)):
        icon, col = ICON[c.outcome]
        con.print(f" [{col}]{icon}[/] [dim]{c.section[:3]}[/] {c.text[:160]}")
        for rule in c.rules:
            con.print(f"     [dim]{_path(rule)}  (confidence {rule['params']['confidence']})")
    n_free = sum(1 for c in t["criteria"] if not c["structured"])
    con.print(f"[dim]+{n_free} criteria in free text to review manually.")
    if r["sites"]:
        s = r["sites"][0]
        con.print(f"Nearest site: {s['name']}, {s['city']}, {s['country']}" + (f" ({s['km']:.0f} km)" if s["km"] is not None else ""))
    con.print(f"[dim]{DISCLAIMER}")


@app.command()
def questions(profile: pathlib.Path = ProfileOpt):
    """The unknown facts that would decide the most trials."""
    try:
        _print_questions(Matcher().match(_load(profile))["questions"])
    except ProfileError as e:
        _fail(e, 2)


@app.command()
def demo():
    """Run the Meera persona end to end (no API key, no network)."""
    con.rule("[bold]TrialPath demo · Meera's mother, 61, HER2+ metastatic breast cancer after trastuzumab and T-DM1")
    match(ROOT / "profiles" / "meera_mom.json", limit=5, json_out=False)


@app.command()
def stats():
    """Store counts, snapshot date and Relate version."""
    import relate
    s = Store().run("stats")[0]
    m = manifest()
    con.print({**s, "snapshot_date": m.get("snapshot_date"), "relate_db": getattr(relate, "__version__", "1.5.0"), "store": "data/trialpath.rl"})


@app.command()
def cypher(statement: str):
    """Read-only Cypher passthrough against the store (writes are rolled back)."""
    try:
        print(json.dumps(Store().cypher(statement), default=str, ensure_ascii=False, indent=1))
    except Exception as e:  # relate raises typed DB-API errors
        _fail(e, 2)


if __name__ == "__main__":
    sys.exit(app())
