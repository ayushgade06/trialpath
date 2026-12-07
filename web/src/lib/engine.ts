// The on-device matcher: a Relate WASM store + the shared Cypher library + the shared verdict logic.
// Runs inside the dedicated worker in the browser, and directly under Node in the parity tests.
import { QUERIES, type QueryName, SCHEMA, ENRICH, LOAD_NODES, LOAD_RELS } from "./queries";
import { criterionOutcome, isFitRule, trialVerdict, type Outcome, type RuleRow, type Verdict } from "./verdict";

export interface Db { execute(query: string, params_json?: string | null): string }

export interface Profile {
  name?: string; note?: string;
  age: number; sex: "FEMALE" | "MALE";
  conditions: string[]; drugs?: string[];
  biomarkers?: Record<string, string | { status: string; value?: number | null }>;
  ecog?: number | null; prior_lines?: number | null;
  setting?: "early" | "metastatic" | null; measurable?: "yes" | "no" | null;
  brain_mets?: "none" | "treated_stable" | "active" | null;
  city?: string | null; lat?: number | null; lon?: number | null; max_km?: number | null;
}
export interface City { name: string; country: string; lat: number; lon: number }
export interface CriterionResult { crit: string; section: string; text: string; outcome: Outcome; confidence: number; rules: RuleRow[] }
export interface TrialResult {
  nct_id: string; title: string; phase: string; status: string; km: number | null; via: string[];
  verdict: Verdict; satisfied: number; unknown: number; violated: number; criteria: CriterionResult[];
}
export interface Question { concept: string; kind: string; decides: number; examples: string[] }
export interface MatchResult {
  funnel: { studied: number; nearby: number; LIKELY_ELIGIBLE: number; NEEDS_INFO: number; EXCLUDED: number };
  results: TrialResult[]; questions: Question[]; ms: number; cypher: { name: string; query: string; ms: number; rows: number }[];
}
export interface GraphPayload {
  nodes: Record<string, Record<string, unknown>[]>;
  rels: { type: string; start: string; skey: string; end: string; ekey: string; rows: { s: string; e: string; p: Record<string, unknown> }[] }[];
}

export const STATUSES = ["RECRUITING", "NOT_YET_RECRUITING"];
const STATE_KEYS: Record<string, string> = {
  ecog: "ECOG performance status", prior_lines: "Prior lines of therapy", setting: "Disease setting",
  measurable: "Measurable disease (RECIST)", brain_mets: "Brain metastases",
};
const ORDER: Record<Verdict, number> = { LIKELY_ELIGIBLE: 0, NEEDS_INFO: 1, EXCLUDED: 2 };
const BATCH = 5000;

export class EngineError extends Error {}

export class Engine {
  constructor(private db: Db, private cities: City[] = []) {}

  /** Execute one statement; Relate reports engine errors in the envelope rather than throwing. */
  exec(query: string, params: Record<string, unknown> = {}): any[] {
    const env = JSON.parse(this.db.execute(query, JSON.stringify(params)));
    if (env.error) throw new EngineError(typeof env.error === "string" ? env.error : JSON.stringify(env.error));
    return env.rows ?? [];
  }

  run(name: QueryName, params: Record<string, unknown> = {}, log?: MatchResult["cypher"]) {
    const t = performance.now();
    const rows = this.exec(QUERIES[name], params);
    log?.push({ name, query: QUERIES[name], ms: performance.now() - t, rows: rows.length });
    return rows;
  }

  /** Replay the exported graph into the store: schema first, then nodes and relationships in UNWIND batches. */
  load(g: GraphPayload, onProgress: (done: number, total: number) => void = () => {}) {
    for (const s of SCHEMA) this.exec(s);
    const total = Object.values(g.nodes).reduce((n, r) => n + r.length, 0) + g.rels.reduce((n, r) => n + r.rows.length, 0);
    let done = 0;
    for (const [label, rows] of Object.entries(g.nodes)) {
      const q = LOAD_NODES.replace("{Label}", label);
      for (let i = 0; i < rows.length; i += BATCH) {
        this.exec(q, { rows: rows.slice(i, i + BATCH) });
        done += Math.min(BATCH, rows.length - i);
        onProgress(done, total);
      }
    }
    for (const r of g.rels) {
      const q = LOAD_RELS.replace("{Start}", r.start).replace("{skey}", r.skey).replace("{End}", r.end).replace("{ekey}", r.ekey).replace("{Type}", r.type);
      for (let i = 0; i < r.rows.length; i += BATCH) {
        this.exec(q, { rows: r.rows.slice(i, i + BATCH) });
        done += Math.min(BATCH, r.rows.length - i);
        onProgress(done, total);
      }
    }
    for (const s of ENRICH) this.exec(s);
  }

  params(profile: Profile, pid = "patient") {
    let { lat = null, lon = null } = profile;
    if (lat == null && profile.city) {
      const c = this.cities.find((x) => x.name.toLowerCase() === profile.city!.toLowerCase());
      if (!c) throw new EngineError(`Unknown city "${profile.city}"`);
      ({ lat, lon } = c);
    }
    if (!profile.conditions?.length) throw new EngineError("Pick a diagnosis first");
    const biomarkers = Object.entries(profile.biomarkers ?? {}).map(([name, v]) =>
      typeof v === "string" ? { name, status: v, value: null } : { name, status: v.status, value: v.value ?? null });
    const states = Object.entries(STATE_KEYS)
      .filter(([k]) => (profile as any)[k] != null)
      .map(([k, name]) => ({ name, value: (profile as any)[k] }));
    return { pid, age: profile.age, sex: profile.sex, max_km: profile.max_km ?? null, lat, lon,
             conditions: profile.conditions, drugs: profile.drugs ?? [], biomarkers, states };
  }

  /** WASM has no explicit transactions, so the patient overlay is created and always deleted around each call. */
  private withPatient<T>(profile: Profile, fn: (p: ReturnType<Engine["params"]>, log: MatchResult["cypher"]) => T): T {
    const p = this.params(profile);
    const log: MatchResult["cypher"] = [];
    this.run("patient_delete", { pid: p.pid });
    this.run("patient_upsert", p, log);
    try {
      return fn(p, log);
    } finally {
      this.run("patient_delete", { pid: p.pid });
    }
  }

  match(profile: Profile): MatchResult {
    const t0 = performance.now();
    return this.withPatient(profile, (p, log) => {
      const cands = this.run("candidates", { pid: p.pid, statuses: STATUSES }, log);
      const near = cands.filter((c) => p.max_km == null || (c.km != null && c.km <= p.max_km));
      const tids = near.map((c) => c.nct_id);
      const prior = this.run("eval_prior_therapy", { pid: p.pid, tids }, log);
      const rules = this.run("eval_rules", { pid: p.pid, tids }, log);
      const results = evaluate(near, prior, rules);
      const undecided = results.filter((t) => t.verdict === "NEEDS_INFO").map((t) => t.nct_id);
      const questions = this.run("decisive_questions", { pid: p.pid, tids: undecided }, log) as Question[];
      const count = (v: Verdict) => results.filter((t) => t.verdict === v).length;
      return {
        funnel: { studied: cands.length, nearby: near.length, LIKELY_ELIGIBLE: count("LIKELY_ELIGIBLE"), NEEDS_INFO: count("NEEDS_INFO"), EXCLUDED: count("EXCLUDED") },
        results, questions, ms: performance.now() - t0, cypher: log,
      };
    });
  }

  explain(nctId: string, profile: Profile) {
    return this.withPatient(profile, (p, log) => {
      const [detail] = this.run("trial_detail", { nct_id: nctId }, log);
      if (!detail) throw new EngineError(`Trial ${nctId} is not in this snapshot`);
      const cand = { nct_id: nctId, title: detail.title, phase: detail.phase, status: detail.status, km: null, via: detail.conditions };
      const prior = this.run("eval_prior_therapy", { pid: p.pid, tids: [nctId] }, log);
      const rules = this.run("eval_rules", { pid: p.pid, tids: [nctId] }, log);
      const sites = this.run("trial_sites", { nct_id: nctId, lat: p.lat, lon: p.lon }, log);
      return { trial: detail, result: evaluate([cand], prior, rules)[0], sites, cypher: log };
    });
  }

  search(query: string, limit = 20) {
    return this.run("search_trials", { query, limit });
  }
}

/** Join rule rows with their evidence paths, compute criterion outcomes and verdicts, rank. Mirrors matcher.evaluate(). */
export function evaluate(cands: any[], priorRows: any[], ruleRows: any[]): TrialResult[] {
  const paths = new Map<string, string[]>();
  for (const p of priorRows) {
    const k = `${p.crit}|${p.rule}|${p.target}`;
    if (!paths.has(k)) paths.set(k, p.evidence);
  }
  const byTrial = new Map<string, Map<string, any[]>>();
  for (const r of ruleRows) {
    const row = { ...r, path: paths.get(`${r.crit}|${r.rule}|${r.target}`) ?? null };
    if (!byTrial.has(r.nct_id)) byTrial.set(r.nct_id, new Map());
    const m = byTrial.get(r.nct_id)!;
    if (!m.has(r.crit)) m.set(r.crit, []);
    m.get(r.crit)!.push(row);
  }
  const results: TrialResult[] = cands.map((c) => {
    const criteria: CriterionResult[] = [...(byTrial.get(c.nct_id) ?? new Map()).entries()].map(([crit, rows]) => {
      const [outcome, confidence] = criterionOutcome(rows);
      return { crit, section: rows[0].section, text: rows[0].text, outcome, confidence,
               rules: rows.map(({ rule, target, params, fact, path }: any) => ({ rule, target, params, fact, path })) };
    });
    const outs = criteria.map((x) => x.outcome);
    const fit = criteria.some((x) => x.outcome === "SATISFIED" && x.rules.some(isFitRule));
    return { nct_id: c.nct_id, title: c.title, phase: c.phase, status: c.status, km: c.km ?? null, via: c.via ?? [],
             verdict: trialVerdict(outs, fit), criteria,
             satisfied: outs.filter((o) => o === "SATISFIED").length, unknown: outs.filter((o) => o === "UNKNOWN").length,
             violated: outs.filter((o) => o === "VIOLATED").length };
  });
  const phaseNum = (p: string) => Math.max(0, ...[...p].filter((ch) => /\d/.test(ch)).map(Number));
  // stable tie-breaks identical to Python's sort key
  return results.sort((a, b) =>
    ORDER[a.verdict] - ORDER[b.verdict] || b.satisfied - a.satisfied || (a.km ?? 1e9) - (b.km ?? 1e9) || phaseNum(b.phase) - phaseNum(a.phase));
}
