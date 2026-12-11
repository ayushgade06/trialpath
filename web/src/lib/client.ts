// Promise RPC to the database worker.
import type { MatchResult, Profile, TrialResult } from "./engine";

export type SampleNode = { id: string; label: string; name: string; at: number };
export type SampleLink = { source: string; target: string; type: string; at: number };
export type BootEvent =
  | { type: "progress"; phase: "download" | "build"; done: number; total: number }
  | { type: "ready"; source: "cache" | "fresh"; storage: "opfs" | "memory"; ms: number; phases: Record<string, number> }
  | { type: "sample"; nodes: SampleNode[]; links: SampleLink[] }
  | { type: "eligibility-ready" }
  | { type: "fatal"; error: string };

export interface Explanation {
  trial: any; result: TrialResult; sites: any[]; cypher: MatchResult["cypher"];
  eligibility: [string, number, string, number][] | null;
}

export class Client {
  private worker = new Worker(new URL("../worker.ts", import.meta.url), { type: "module" });
  private seq = 0;
  private pending = new Map<number, [(v: any) => void, (e: Error) => void]>();

  constructor(onBoot: (e: BootEvent) => void) {
    this.worker.onmessage = (e) => {
      const m = e.data;
      if (m.id == null) return onBoot(m);
      const p = this.pending.get(m.id);
      this.pending.delete(m.id);
      m.ok ? p?.[0](m.data) : p?.[1](new Error(m.error));
    };
    this.worker.onerror = (e) => onBoot({ type: "fatal", error: e.message || "The database worker crashed" });
  }

  private call<T>(type: string, args: Record<string, unknown> = {}): Promise<T> {
    const id = ++this.seq;
    return new Promise((res, rej) => {
      this.pending.set(id, [res, rej]);
      this.worker.postMessage({ id, type, ...args });
    });
  }

  match = (profile: Profile) => this.call<MatchResult>("match", { profile });
  explain = (nct_id: string, profile: Profile) => this.call<Explanation>("explain", { nct_id, profile });
  search = (query: string) => this.call<any[]>("search", { query });
  listProfiles = () => this.call<{ id: string; name: string; json: string; saved_at: string }[]>("listProfiles");
  saveProfile = (id: string, name: string, profile: Profile) => this.call("saveProfile", { id, name, profile });
  deleteProfile = (id: string) => this.call("deleteProfile", { id });
}
