"""Drive the MCP server over stdio with the official client."""
import asyncio, json, pathlib, sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = pathlib.Path(__file__).resolve().parent.parent
MEERA = json.loads((ROOT / "profiles/meera_mom.json").read_text())


async def _session_calls():
    params = StdioServerParameters(command=sys.executable, args=["-m", "trialpath.mcp_server"], cwd=str(ROOT))
    async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
        await s.initialize()
        tools = {t.name for t in (await s.list_tools()).tools}
        out = {"tools": tools}
        for name, args in [("find_trials", {"profile": MEERA, "limit": 3}),
                           ("decisive_questions", {"profile": MEERA}),
                           ("search_trials", {"query": "HER2 low antibody drug conjugate", "limit": 5}),
                           ("find_trials", {"profile": {"age": "old"}}),
                           ("explain_trial", {"nct_id": "NCT00000000", "profile": MEERA})]:
            res = await s.call_tool(name, args)
            out.setdefault(name, []).append(json.loads(res.content[0].text))
        first = out["find_trials"][0]["trials"][0]["nct_id"]
        res = await s.call_tool("explain_trial", {"nct_id": first, "profile": MEERA})
        out["explain_ok"] = json.loads(res.content[0].text)
        return out


def test_mcp_tools():
    out = asyncio.run(_session_calls())
    assert out["tools"] == {"find_trials", "explain_trial", "decisive_questions", "search_trials"}
    ok, bad = out["find_trials"]
    assert ok["funnel"]["studied"] > 0 and len(ok["trials"]) == 3 and "disclaimer" in ok and ok["snapshot_date"]
    assert bad["error"]["kind"] == "invalid_profile"
    assert out["decisive_questions"][0]["questions"]
    assert out["search_trials"][0]["hits"]
    assert out["explain_trial"][0]["error"]["kind"] == "not_found"
    assert out["explain_ok"]["criteria"] and out["explain_ok"]["verdict"]
