import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Route as RouteIcon, Lock } from "lucide-react";
import { Client, type BootEvent, type SampleLink, type SampleNode } from "./lib/client";
import type { MatchResult, Profile } from "./lib/engine";
import { PERSONAS } from "./lib/vocab";
import { ProfilePanel, type Meta } from "./components/ProfilePanel";
import { Results } from "./components/Results";
import { Questions } from "./components/Questions";
import { TrialDrawer } from "./components/TrialDrawer";
import { AboutDialog, LoadScreen, PrintSheet } from "./components/Screens";

type Boot = { phase: string; done: number; total: number; error: string | null; ready: boolean; storage: string; sample: { nodes: SampleNode[]; links: SampleLink[] } | null };

export function App() {
  const [boot, setBoot] = useState<Boot>({ phase: "start", done: 0, total: 0, error: null, ready: false, storage: "memory", sample: null });
  const client = useMemo(() => new Client((e: BootEvent) => {
    if (e.type === "progress") setBoot((b) => ({ ...b, phase: e.phase, done: e.done, total: e.total }));
    if (e.type === "ready") { (window as any).__trialpathBoot = e.phases; setBoot((b) => ({ ...b, ready: true, storage: e.storage })); }
    if (e.type === "sample") setBoot((b) => ({ ...b, sample: { nodes: e.nodes, links: e.links } }));
    if (e.type === "fatal") setBoot((b) => ({ ...b, error: e.error }));
  }), []);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [profile, setProfile] = useState<Profile>(PERSONAS[0].profile);
  const [personaId, setPersonaId] = useState<string | null>(PERSONAS[0].id);
  const [result, setResult] = useState<MatchResult | null>(null);
  const [matchError, setMatchError] = useState<string | null>(null);
  const [openNct, setOpenNct] = useState<string | null>(null);
  const [change, setChange] = useState<string | null>(null);
  const [flash, setFlash] = useState<Set<string>>(new Set());
  const [notice, setNotice] = useState<string | null>(null);
  const [saved, setSaved] = useState<{ id: string; name: string; json: string }[]>([]);
  const [view, setView] = useState<"profile" | "results">("results");
  const about = useRef<HTMLDialogElement>(null);
  const seq = useRef(0);
  const pendingChange = useRef<null | ((r: MatchResult) => void)>(null);

  useEffect(() => { fetch("data/meta.json").then((r) => r.json()).then(setMeta, (e) => setBoot((b) => ({ ...b, error: String(e) }))); }, []);
  useEffect(() => { if (boot.ready) client.listProfiles().then(setSaved, () => {}); }, [boot.ready, client]);

  // Re-match on every profile change (debounced); drop stale responses.
  useEffect(() => {
    if (!boot.ready) return;
    const n = ++seq.current;
    const t = setTimeout(() => {
      client.match(profile).then((r) => {
        if (n !== seq.current) return;
        setMatchError(null);
        pendingChange.current?.(r);
        pendingChange.current = null;
        setResult(r);
      }, (e) => n === seq.current && setMatchError(e.message));
    }, 120);
    return () => clearTimeout(t);
  }, [profile, boot.ready, client]);

  const edit = useCallback((p: Profile) => { setProfile(p); setPersonaId(null); setChange(null); }, []);

  const answer = useCallback((p: Profile, concept: string, label: string) => {
    const before = new Map(result?.results.map((t) => [t.nct_id, t.verdict]));
    pendingChange.current = (r) => {
      const moved = r.results.filter((t) => before.get(t.nct_id) === "NEEDS_INFO" && t.verdict !== "NEEDS_INFO");
      const likely = moved.filter((t) => t.verdict === "LIKELY_ELIGIBLE").length;
      const excluded = moved.filter((t) => t.verdict === "EXCLUDED").length;
      setChange(moved.length
        ? `"${label}" for ${concept.toLowerCase()} settled ${moved.length} trials: ${likely} now likely eligible, ${excluded} excluded. Matched in ${Math.round(r.ms)} ms, offline.`
        : `"${label}" for ${concept.toLowerCase()} is recorded. No trial changed group: they still wait on other facts.`);
      setFlash(new Set(moved.filter((t) => t.verdict === "LIKELY_ELIGIBLE").map((t) => t.nct_id)));
    };
    setProfile(p);
  }, [result]);

  const choosePersona = (id: string) => {
    const p = PERSONAS.find((x) => x.id === id)!;
    setProfile(p.profile); setPersonaId(id); setChange(null); setFlash(new Set()); setView("results");
  };

  const save = async () => {
    const id = personaId ? `${personaId}-${Date.now()}` : crypto.randomUUID();
    const name = `${profile.name ?? "Profile"} · ${new Date().toLocaleDateString()}`;
    try {
      await client.saveProfile(id, name, profile);
      setSaved(await client.listProfiles());
      setNotice(boot.storage === "opfs" ? `Saved "${name}" in this browser.` : `Saved "${name}" for this visit only: this browser has no private storage for TrialPath.`);
    } catch (e: any) { setNotice(`Could not save: ${e.message}`); }
  };

  const diagnosis = meta?.conditions.find((c) => c.cid === profile.conditions[0])?.name ?? "this cancer";

  if (!boot.ready || !meta) return <LoadScreen phase={boot.phase} done={boot.done} total={boot.total} error={boot.error} store={meta?.store} sample={boot.sample} />;

  return (
    <>
      <div className="app">
        <header className="topbar">
          <span className="brand"><RouteIcon size={22} aria-hidden /> TrialPath</span>
          <span className="meta">{meta.store.trials.toLocaleString()} recruiting breast and lung cancer trials · ClinicalTrials.gov, {meta.snapshot_date}</span>
          <span className="spacer" />
          <button className="device" onClick={() => about.current?.showModal()}><Lock size={15} aria-hidden /> Runs on this device</button>
        </header>
        <nav className="mobile-tabs" role="tablist" aria-label="Sections">
          <button role="tab" aria-selected={view === "profile"} onClick={() => setView("profile")}>Profile</button>
          <button role="tab" aria-selected={view === "results"} onClick={() => setView("results")}>Trials</button>
        </nav>
        <div className="workbench" data-view={view}>
          <aside className="pane profile" aria-label="Patient profile">
            <ProfilePanel meta={meta} profile={profile} personaId={personaId} onChange={edit} onPersona={choosePersona}
              saved={saved} onSave={save} onLoadSaved={(p) => { setProfile(p); setPersonaId(null); }}
              onDeleteSaved={async (id) => { await client.deleteProfile(id); setSaved(await client.listProfiles()); }} />
          </aside>
          <main className="pane results-pane">
            {matchError ? <div className="results"><p className="notice" role="alert">{matchError}</p></div>
              : result ? (
                <Results result={result} diagnosis={diagnosis} onOpen={setOpenNct} flashIds={flash} radius={profile.max_km ?? null}
                  notice={notice} onDismissNotice={() => setNotice(null)} onPrint={() => window.print()}
                  onWiden={profile.max_km != null ? () => edit({ ...profile, max_km: null }) : null} />
              ) : <div className="results"><p className="hint">Matching…</p></div>}
          </main>
          <aside className="pane rail" aria-label="Questions to ask">
            {result && <Questions questions={result.questions} profile={profile} onAnswer={answer} change={change} />}
          </aside>
        </div>
      </div>
      <TrialDrawer client={client} nctId={openNct} profile={profile} onClose={() => setOpenNct(null)} />
      <AboutDialog ref={about} storage={boot.storage} snapshot={meta.snapshot_date} />
      <PrintSheet result={result} profile={profile} diagnosis={diagnosis} snapshot={meta.snapshot_date} />
    </>
  );
}
