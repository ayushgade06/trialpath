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
