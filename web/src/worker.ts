/// <reference lib="webworker" />
// Dedicated worker that owns the Relate WASM database. OPFS (durable browser storage) only works here.
import init, { RelateDb } from "@relate/relate-wasm";
import wasmUrl from "@relate/relate-wasm/relate_bg.wasm?url";
import { Engine, type GraphPayload } from "./lib/engine";

type Req = { id: number; type: string; [k: string]: any };
const post = (m: any) => (self as unknown as DedicatedWorkerGlobalScope).postMessage(m);
let engine: Engine;
let profiles: Engine;
let eligibility: Record<string, [string, number, string, number][]> | null = null;
let storage: "opfs" | "memory" = "memory";
// Worker lives at src/worker.ts (dev) or assets/worker-*.js (build): data/ is one level up in both.
const dataUrl = (f: string) => new URL("../data/" + f, self.location.href).href;

async function gunzipJson<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Could not load ${url} (${res.status})`);
  // Some servers send .gz with Content-Encoding: gzip (already inflated by fetch); others send raw bytes.
  const buf = new Uint8Array(await res.arrayBuffer());
  const raw = buf[0] === 0x1f && buf[1] === 0x8b ? new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream("gzip"))) : new Response(buf);
  const text = await raw.text();
  return JSON.parse(text);
}

/** A real slice of the graph for the load screen: 20 trials and their neighbourhood. `at` is the load
 *  progress (nodes plus relationships written) at which the screen shows each node and link. */
function sample(g: GraphPayload) {
  const CAPS: Record<string, number> = { RECRUITS_AT: 3, TESTS: 2, HAS_CRITERION: 6 };
  const keyOf: Record<string, string> = {};
  for (const r of g.rels) { keyOf[r.start] = r.skey; keyOf[r.end] = r.ekey; }
  const total = Object.values(g.nodes).reduce((n, r) => n + r.length, 0) + g.rels.reduce((n, r) => n + r.rows.length, 0);
  const out = new Map<string, { type: string; target: string }[]>();
  for (const r of g.rels) for (const row of r.rows) {
    const s = `${r.start}:${row.s}`;
    if (!out.has(s)) out.set(s, []);
    out.get(s)!.push({ type: r.type, target: `${r.end}:${row.e}` });
  }
  const crit = (id: string) => (out.get(id) ?? []).filter((l) => l.type === "HAS_CRITERION").length;
  const seeds = [...out.keys()].filter((k) => k.startsWith("Trial:")).sort((a, b) => crit(b) - crit(a)).slice(0, 20);
  // Trial k and its neighbourhood appear at the k-th share of the load, so the picture grows in connected clusters.
  const step = (k: number) => Math.round(((k + 1) / (seeds.length + 1)) * total);
  const first = new Map<string, number>(); // node id -> step it first appears at
  const links: { source: string; target: string; type: string; at: number }[] = [];
  seeds.forEach((seed, k) => {
    if (!first.has(seed)) first.set(seed, step(k));
    let frontier = [seed];
    for (let depth = 0; depth < 4; depth++) {
      const next: string[] = [];
      for (const id of frontier) {
        const seen: Record<string, number> = {};
        for (const l of out.get(id) ?? []) {
          if ((seen[l.type] = (seen[l.type] ?? 0) + 1) > (CAPS[l.type] ?? 8)) continue;
          links.push({ source: id, target: l.target, type: l.type, at: step(k) });
          if (!first.has(l.target)) { first.set(l.target, step(k)); next.push(l.target); }
        }
      }
      frontier = next;
    }
  });
  const nodes: { id: string; label: string; name: string; at: number }[] = [];
  for (const [label, rows] of Object.entries(g.nodes)) for (const row of rows as any[]) {
    const id = `${label}:${row[keyOf[label]]}`;
    if (first.has(id)) nodes.push({ id, label, name: String(row.name ?? row.title ?? row.text ?? row[keyOf[label]]).slice(0, 90), at: first.get(id)! });
  }
  const have = new Set(nodes.map((n) => n.id));
  const uniq = new Set<string>();
  return { nodes, links: links.filter((l) => have.has(l.target) && !uniq.has(l.source + ">" + l.target) && uniq.add(l.source + ">" + l.target)) };
}

async function boot() {
  const t0 = performance.now();
  await init({ module_or_path: wasmUrl });
  const meta = await (await fetch(dataUrl("meta.json"))).json();
  // The trial graph lives in memory: rebuilding it (~10 s) beats reopening it from OPFS (~25 s, measured in Chrome).
  // Only saved profiles go to OPFS, in their own small store.
  engine = new Engine(new RelateDb(), meta.cities);
  try {
    profiles = new Engine(await RelateDb.open("opfs://trialpath-profiles"), meta.cities);
    storage = "opfs";
  } catch {
    profiles = new Engine(new RelateDb(), meta.cities); // OPFS unavailable (private window, old browser)
  }
  const source = "fresh";
  post({ type: "progress", phase: "download", done: 0, total: 1 });
  const tDl = performance.now();
  const graph = await gunzipJson<GraphPayload>(dataUrl("graph.json.gz"));
  const tLoad = performance.now();
  post({ type: "sample", ...sample(graph) });
  engine.load(graph, (done, total) => post({ type: "progress", phase: "build", done, total }));
  post({ type: "ready", source, storage, ms: Math.round(performance.now() - t0),
    phases: { init: Math.round(tDl - t0), download: Math.round(tLoad - tDl), build: Math.round(performance.now() - tLoad) } });
  eligibility = await gunzipJson(dataUrl("eligibility.json.gz")); // free-text criteria for the trial drawer
  post({ type: "eligibility-ready" });
}

const handlers: Record<string, (r: Req) => any> = {
  match: (r) => engine.match(r.profile),
  explain: (r) => ({ ...engine.explain(r.nct_id, r.profile), eligibility: eligibility?.[r.nct_id] ?? null }),
  search: (r) => engine.search(r.query, r.limit ?? 20),
  listProfiles: () => profiles.run("profiles_list"),
  saveProfile: (r) => profiles.run("profiles_save", { id: r.id, name: r.name, json: JSON.stringify(r.profile), saved_at: new Date().toISOString() }),
  deleteProfile: (r) => profiles.run("profiles_delete", { id: r.id }),
};

self.onmessage = (e: MessageEvent<Req>) => {
  const r = e.data;
  try {
    post({ id: r.id, ok: true, data: handlers[r.type](r) });
  } catch (err) {
    post({ id: r.id, ok: false, error: err instanceof Error ? err.message : String(err) });
  }
};

boot().catch((err) => post({ type: "fatal", error: err instanceof Error ? err.message : String(err) }));
