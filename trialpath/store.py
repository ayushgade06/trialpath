"""Embedded access to the committed Relate store. Every query is loaded from queries/*.cypher."""
import functools, json, pathlib
import relate

ROOT = pathlib.Path(__file__).resolve().parent.parent
QUERIES = ROOT / "queries" if (ROOT / "queries").exists() else pathlib.Path(__file__).parent / "_queries"
DEFAULT_STORE = ROOT / "data" / "trialpath.rl"


@functools.cache
def query(name: str) -> str:
    return (QUERIES / f"{name}.cypher").read_text(encoding="utf-8")


def manifest() -> dict:
    p = ROOT / "data" / "MANIFEST.json"
    return json.loads(p.read_text()) if p.exists() else {}


class Store:
    """One connection, never auto-committing: per-request Patient overlays are rolled back, so the .rl is never modified."""

    def __init__(self, path: str | pathlib.Path = DEFAULT_STORE):
        if not pathlib.Path(path).exists():
            raise FileNotFoundError(f"Relate store not found: {path} (run `make store`)")
        self.conn = relate.connect(str(path))
        self.conn.autocommit = False

    def run(self, name: str, **params) -> list[dict]:
        return [dict(r) for r in self.conn.execute(query(name), params).fetchall()]

    def cypher(self, statement: str, **params) -> list[dict]:
        try:
            return [dict(r) for r in self.conn.execute(statement, params).fetchall()]
        finally:
            self.conn.rollback()  # read-only passthrough: discard any writes

    def rollback(self):
        self.conn.rollback()

    def close(self):
        self.conn.rollback()
        self.conn.close()
