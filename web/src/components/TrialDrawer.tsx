// Trial detail: the criteria sheet marked up in highlighter, each structured criterion with its evidence route.
import { useEffect, useRef, useState } from "react";
import { X, ExternalLink, Check, HelpCircle, Ban, Loader2 } from "lucide-react";
import type { Client, Explanation } from "../lib/client";
import type { Profile, CriterionResult } from "../lib/engine";
import { Route } from "./Route";
import { VERDICT, fmtKm } from "../lib/vocab";
import { CypherLog } from "./CypherLog";
import { ruleOutcome } from "../lib/verdict";

export const OutcomeIcon = ({ outcome, size = 18 }: { outcome: string; size?: number }) =>
  outcome === "SATISFIED" || outcome === "LIKELY_ELIGIBLE" ? <Check size={size} className="c-ok" aria-label="Met" />
  : outcome === "VIOLATED" || outcome === "EXCLUDED" ? <Ban size={size} className="c-no" aria-label="Not met" />
  : <HelpCircle size={size} className="c-ask" aria-label="Unknown" />;

const OUTCOME_TEXT: Record<string, string> = { SATISFIED: "Met", VIOLATED: "Not met", UNKNOWN: "Unknown" };

function Highlighted({ text, phrases }: { text: string; phrases: string[] }) {
  const ps = phrases.filter(Boolean).sort((a, b) => b.length - a.length);
  const spans: [number, number][] = [];
  for (const p of ps) {
    const i = text.toLowerCase().indexOf(p.toLowerCase());
    if (i >= 0 && !spans.some(([a, b]) => i < b && i + p.length > a)) spans.push([i, i + p.length]);
  }
  spans.sort((a, b) => a[0] - b[0]);
  const out: React.ReactNode[] = [];
  let at = 0;
  spans.forEach(([a, b], k) => { out.push(text.slice(at, a), <mark key={k}>{text.slice(a, b)}</mark>); at = b; });
  out.push(text.slice(at));
  return <span className="sentence">{out}</span>;
}

function CriterionRow({ c }: { c: CriterionResult }) {
  return (
    <li>
      <OutcomeIcon outcome={c.outcome} />
      <div>
        <Highlighted text={c.text} phrases={c.rules.map((r) => r.params.match)} />
        <div className="meta">
          {OUTCOME_TEXT[c.outcome]} · {c.section === "inclusion" ? "inclusion" : "exclusion"} criterion · extraction confidence {c.confidence.toFixed(2)}
          {c.outcome === "UNKNOWN" && c.rules.some((r) => r.params.confidence < 0.8) && " · low confidence, so it can only ever ask, never exclude"}
        </div>
        {c.rules.map((r, i) => <Route key={i} rule={r} crit={c.crit} outcome={ruleOutcome(r)} />)}
      </div>
    </li>
  );
}

export function TrialDrawer({ client, nctId, profile, onClose }: { client: Client; nctId: string | null; profile: Profile; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [data, setData] = useState<Explanation | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const d = ref.current!;
    if (nctId && !d.open) d.showModal();
    if (!nctId && d.open) d.close();
    if (!nctId) return;
    setData(null); setError(null);
    let live = true;
    client.explain(nctId, profile).then((x) => live && setData(x), (e) => live && setError(e.message));
    return () => { live = false; };
  }, [nctId, profile, client]);

  const r = data?.result;
  const order = { VIOLATED: 0, UNKNOWN: 1, SATISFIED: 2 } as const;
  const crits = r ? [...r.criteria].sort((a, b) => order[a.outcome] - order[b.outcome]) : [];
  const free = (data?.eligibility ?? []).filter((x) => !x[3]);

  return (
    <dialog ref={ref} className="drawer" onClose={onClose} onClick={(e) => e.target === ref.current && ref.current?.close()} aria-labelledby="drawer-title">
      <div className="drawer-inner">
        <header className="drawer-head">
          <div className="top">
            {r ? <span className={`verdict ${VERDICT[r.verdict].tone}`}><OutcomeIcon outcome={r.verdict} size={16} />{VERDICT[r.verdict].label}</span> : <span />}
            <button className="btn btn-ghost" onClick={() => ref.current?.close()} aria-label="Close trial details"><X size={20} /></button>
          </div>
          <h2 id="drawer-title">{data?.trial.title ?? (error ? "Could not open this trial" : "Opening trial…")}</h2>
          {data && (
            <p className="hint">
              <span className="mono">{data.trial.nct_id}</span> · {data.trial.phase} · {data.trial.status.replaceAll("_", " ").toLowerCase()} ·{" "}
              <a href={data.trial.url} target="_blank" rel="noreferrer">Official record on ClinicalTrials.gov <ExternalLink size={13} /></a>
            </p>
          )}
        </header>
        <div className="drawer-body">
          {error && <p className="notice">{error}</p>}
          {!data && !error && <p className="hint"><Loader2 size={16} className="spin" /> Evaluating every criterion against the profile…</p>}
          {r && (
            <section>
              <h3>Why this verdict</h3>
              {crits.length === 0 ? (
                <p className="hint">None of this trial's criteria could be read into the graph, so everything below needs a person to review.</p>
              ) : (
                <ul className="crit">{crits.map((c) => <CriterionRow key={c.crit} c={c} />)}</ul>
              )}
            </section>
          )}
          {data && (
            <section className="freetext">
              <details>
                <summary>{free.length ? `${free.length} more criteria to review with the trial team` : "Full eligibility text"}</summary>
                {data.eligibility == null ? <p>The full text is still loading.</p> : (
                  <>
                    {(["i", "e"] as const).map((s) => free.some((x) => x[0] === s) && (
                      <div key={s}>
                        <h4>{s === "i" ? "Inclusion" : "Exclusion"}</h4>
                        <ol>{free.filter((x) => x[0] === s).map((x) => <li key={x[1]} value={x[1]}>{x[2]}</li>)}</ol>
                      </div>
                    ))}
                  </>
                )}
              </details>
            </section>
          )}
          {data && (
            <section>
              <h3>Open sites</h3>
              {data.sites.length === 0 ? <p className="hint">This record lists no open site with a location.</p> : (
                <ul className="sites">
                  {data.sites.slice(0, 10).map((s, i) => (
                    <li key={i}><span>{s.name}<br /><span className="hint">{s.city}, {s.country}</span></span><strong>{fmtKm(s.km)}</strong></li>
                  ))}
                </ul>
              )}
            </section>
          )}
          {data && <CypherLog log={data.cypher} />}
        </div>
      </div>
    </dialog>
  );
}
