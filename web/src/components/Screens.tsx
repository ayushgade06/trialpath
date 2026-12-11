// Load screen, the privacy dialog, and the printable discussion sheet.
import { forwardRef } from "react";
import { Lock, Route as RouteIcon } from "lucide-react";
import type { MatchResult, Profile } from "../lib/engine";
import type { SampleLink, SampleNode } from "../lib/client";
import { KINDS, LoadGraph } from "./LoadGraph";
import { QUESTIONS, VERDICT, fmtKm, nf } from "../lib/vocab";

export function LoadScreen({ phase, done, total, error, store, sample }: {
  phase: string; done: number; total: number; error: string | null; store?: Record<string, number>;
  sample: { nodes: SampleNode[]; links: SampleLink[] } | null;
}) {
  const pct = total ? Math.round((done / total) * 100) : 0;
  const counts = store ? [store.trials, store.structured_criteria, store.facilities, null] : [];
  return (
    <main className="loading">
      <div className="loading-copy">
        <span className="brand"><RouteIcon size={20} aria-hidden /> TrialPath</span>
        <h1>Building the trial graph in this tab</h1>
        <p>
          {store ? `${nf(store.trials)} recruiting breast and lung cancer trials, ${nf(store.facilities)} hospitals and ${nf(store.structured_criteria)} machine-readable eligibility rules` : "Recruiting cancer trials, hospitals and eligibility rules"}{" "}
          are loading into Relate, a graph database running inside your browser. Nothing you type later leaves this device.
        </p>
        {error ? (
          <p className="notice" role="alert">The graph could not load: {error}. Reload the page to try again. If it keeps failing, use a current version of Chrome, Edge or Firefox.</p>
        ) : (
          <div className="load-progress">
            <div className="bar" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label="Graph loading"><span style={{ transform: `scaleX(${phase === "download" ? 0.04 : pct / 100})` }} /></div>
            <p className="status">
              <span>{phase === "download" ? "Downloading the snapshot, about 3 MB" : phase === "build" ? `${nf(done)} of ${nf(total)} nodes and relationships` : "Starting the database"}</span>
              <span className="mono">{pct}%</span>
            </p>
          </div>
        )}
        <ul className="legend">
          {KINDS.map((k, i) => (
            <li key={k.label}><span className="swatch" style={{ background: k.color }} /><span className="mono">{counts[i] != null ? nf(counts[i]!) : ""}</span>{k.name}</li>
          ))}
        </ul>
        <p className="status">The picture is 20 real trials from the snapshot and what they link to, added as the load progresses. After this, matching runs without the network.</p>
      </div>
      {sample ? <LoadGraph nodes={sample.nodes} links={sample.links} done={phase === "build" ? done : 0} /> : <div className="load-graph" />}
    </main>
  );
}

export const AboutDialog = forwardRef<HTMLDialogElement, { storage: string; snapshot: string }>(({ storage, snapshot }, ref) => (
  <dialog ref={ref} className="about" aria-labelledby="about-title" onClick={(e) => e.target === e.currentTarget && e.currentTarget.close()}>
    <h2 id="about-title"><Lock size={18} /> Runs on this device</h2>
    <ul>
      <li>The trial graph is a Relate database compiled to WebAssembly, running in a background thread of this tab.</li>
      <li>After the snapshot downloads, matching makes no network requests. The profile you enter is never sent anywhere.</li>
      <li>{storage === "opfs" ? "Profiles you save are kept in this browser's private storage (OPFS) and nowhere else. Clear site data to remove them." : "This browser doesn't offer private storage here, so saved profiles last only until you close the tab."}</li>
      <li>Trial data: ClinicalTrials.gov snapshot from {snapshot}. Disease hierarchy: MeSH (NLM).</li>
    </ul>
    <p className="hint">TrialPath is decision support for a conversation with a clinician, not medical advice.</p>
    <form method="dialog"><button className="btn btn-primary">Close</button></form>
  </dialog>
));

export function PrintSheet({ result, profile, diagnosis, snapshot }: { result: MatchResult | null; profile: Profile; diagnosis: string; snapshot: string }) {
  if (!result) return null;
  const pick = (v: keyof typeof VERDICT, n: number) => result.results.filter((t) => t.verdict === v).slice(0, n);
  const table = (rows: ReturnType<typeof pick>) => (
    <table>
      <thead><tr><th>Trial</th><th>Phase</th><th>Nearest open site</th><th>Open questions</th></tr></thead>
      <tbody>
        {rows.map((t) => (
          <tr key={t.nct_id}>
            <td><strong>{t.nct_id}</strong> {t.title}<div className="small">clinicaltrials.gov/study/{t.nct_id}</div></td>
            <td>{t.phase}</td><td>{fmtKm(t.km)}</td>
            <td className="small">{t.criteria.filter((c) => c.outcome === "UNKNOWN").map((c) => c.rules[0]?.target).filter((x, i, a) => x && a.indexOf(x) === i).join(", ") || "None"}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
  return (
    <div className="print-sheet">
      <h1>Clinical trials to discuss: {profile.name ?? "patient"}</h1>
      <p className="small">{diagnosis} · age {profile.age} · prepared with TrialPath from a ClinicalTrials.gov snapshot ({snapshot}). Not medical advice: the trial team decides eligibility.</p>
      <h2>Likely eligible ({nf(result.funnel.LIKELY_ELIGIBLE)})</h2>
      {table(pick("LIKELY_ELIGIBLE", 12))}
      <h2>Worth asking about: need more information ({nf(result.funnel.NEEDS_INFO)})</h2>
      {table(pick("NEEDS_INFO", 8))}
      <h2>Questions for the oncologist</h2>
      <ol>{result.questions.filter((q) => QUESTIONS[q.concept]).map((q) => <li key={q.concept}>{QUESTIONS[q.concept].ask} <span className="small">(settles {q.decides} trials)</span></li>)}</ol>
    </div>
  );
}
