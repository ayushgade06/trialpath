// CLI ⇄ WASM parity: the same queries/*.cypher over the exported graph must reproduce the Python golden verdicts exactly.
import { readFileSync, readdirSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { describe, expect, it, beforeAll } from "vitest";
import { initSync, RelateDb } from "@relate/relate-wasm";
import { Engine, type Profile } from "../../src/lib/engine";

const root = new URL("../../../", import.meta.url);
const meta = JSON.parse(readFileSync(new URL("web/public/data/meta.json", root), "utf8"));
let engine: Engine;

beforeAll(() => {
  initSync({ module: readFileSync(new URL("web/node_modules/@relate/relate-wasm/relate_bg.wasm", root)) });
  engine = new Engine(new RelateDb(), meta.cities);
  const t = performance.now();
  engine.load(JSON.parse(gunzipSync(readFileSync(new URL("web/public/data/graph.json.gz", root))).toString("utf8")));
  console.log(`graph loaded in ${Math.round(performance.now() - t)} ms`);
});

describe.each(readdirSync(new URL("profiles/", root)).filter((f) => f.endsWith(".json")))("%s", (file) => {
  it("matches the Python golden verdicts", () => {
    const profile: Profile = JSON.parse(readFileSync(new URL(`profiles/${file}`, root), "utf8"));
    const gold = JSON.parse(readFileSync(new URL(`tests/golden/${file}`, root), "utf8"));
    const r = engine.match(profile);
    console.log(file, `${Math.round(r.ms)} ms`, r.funnel);
    expect(r.funnel).toEqual(gold.funnel);
    expect(Object.fromEntries(r.results.map((t) => [t.nct_id, t.verdict]))).toEqual(gold.verdicts);
    expect(r.questions.map((q) => [q.concept, q.decides])).toEqual(gold.questions);
  });
});

it("explains a trial with an evidence path", () => {
  const profile: Profile = JSON.parse(readFileSync(new URL("profiles/meera_mom.json", root), "utf8"));
  const r = engine.match(profile);
  const excluded = r.results.find((t) => t.criteria.some((c) => c.outcome === "VIOLATED" && c.rules.some((x) => x.path)))!;
  const e = engine.explain(excluded.nct_id, profile);
  expect(e.result.verdict).toBe("EXCLUDED");
  expect(e.result.criteria.some((c) => c.rules.some((x) => x.path && x.path[0] === "patient"))).toBe(true);
  // the overlay never persists
  expect(engine.exec("MATCH (p:Patient) RETURN count(p) AS n")[0].n).toBe(0);
});
