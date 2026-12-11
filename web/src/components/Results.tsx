import { useMemo, useState } from "react";
import { Printer } from "lucide-react";
import type { MatchResult, TrialResult } from "../lib/engine";
import type { Verdict } from "../lib/verdict";
import { VERDICT, nf } from "../lib/vocab";
import { OutcomeIcon } from "./TrialDrawer";
import { CypherLog } from "./CypherLog";

const PAGE = 40;

function headline(f: MatchResult["funnel"], diagnosis: string) {
  if (f.studied === 0) return `No recruiting trials in this snapshot study ${diagnosis.toLowerCase()} for this age and sex.`;
  if (f.LIKELY_ELIGIBLE > 0) return `${nf(f.LIKELY_ELIGIBLE)} ${f.LIKELY_ELIGIBLE === 1 ? "trial looks" : "trials look"} open to this patient. ${nf(f.NEEDS_INFO)} more depend on facts we don't have yet.`;
  if (f.NEEDS_INFO > 0) return `No trial is a clear match yet, but ${nf(f.NEEDS_INFO)} depend on facts we don't have.`;
  return "Every nearby trial is excluded by at least one rule.";
}

function Row({ t, onOpen, flash }: { t: TrialResult; onOpen: () => void; flash: boolean }) {
  const why = t.verdict === "EXCLUDED" ? t.criteria.find((c) => c.outcome === "VIOLATED")?.text : null;
  return (
    <li><button type="button" className={`trow ${flash ? "flash" : ""}`} onClick={onOpen}>
      <span className="icon"><OutcomeIcon outcome={t.verdict} /></span>
      <span>
        <span className="title">{t.title}</span>
        <span className="sub">
          <span className="mono">{t.nct_id}</span><span>{t.phase}</span>
          <span>{t.satisfied} met{t.unknown ? `, ${t.unknown} unknown` : ""}{t.violated ? `, ${t.violated} not met` : ""}</span>
          {t.status === "NOT_YET_RECRUITING" && <span>Opening soon</span>}
        </span>
      </span>
      <span className="km">{t.km == null ? "No open site" : <><strong>{t.km < 1 ? "0" : nf(Math.round(t.km))}</strong> km away</>}</span>
      {why && <span className="why">Not met: {why.length > 170 ? why.slice(0, 170) + "…" : why}</span>}
    </button></li>
  );
}

export function Results({ result, diagnosis, onOpen, flashIds, notice, onDismissNotice, onWiden, radius, onPrint }: {
  result: MatchResult; diagnosis: string; onOpen: (nct: string) => void; flashIds: Set<string>;
  notice: string | null; onDismissNotice: () => void; onWiden: (() => void) | null; radius: number | null; onPrint: () => void;
}) {
  const [tab, setTab] = useState<Verdict>("LIKELY_ELIGIBLE");
  const [limit, setLimit] = useState(PAGE);
  const [filter, setFilter] = useState("");
  const f = result.funnel;
  const rows = useMemo(() => {
    const s = filter.trim().toLowerCase();
    return result.results.filter((t) => t.verdict === tab && (!s || t.title.toLowerCase().includes(s) || t.nct_id.toLowerCase().includes(s)));
  }, [result, tab, filter]);
  const total = f.nearby || 1;

  return (
    <div className="results">
      {notice && <div className="notice" role="status">{notice}<button className="btn btn-ghost" onClick={onDismissNotice}>Dismiss</button></div>}
      <h1 className="headline" aria-live="polite">{headline(f, diagnosis)}</h1>
      <p className="headline-sub">
        {nf(f.studied)} recruiting trials study {diagnosis.toLowerCase()} or a broader cancer category it belongs to.{" "}
        {radius != null ? `${nf(f.nearby)} have an open site within ${nf(radius)} km.` : "Showing sites anywhere in the world."}{" "}
        Matched in {Math.round(result.ms)} ms on this device.
      </p>
      <div className="funnel" title={`${nf(f.LIKELY_ELIGIBLE)} likely eligible · ${nf(f.NEEDS_INFO)} need info · ${nf(f.EXCLUDED)} excluded`} aria-hidden>
        <span className="f-ok" style={{ flexGrow: f.LIKELY_ELIGIBLE / total }} />
        <span className="f-ask" style={{ flexGrow: f.NEEDS_INFO / total }} />
        <span className="f-no" style={{ flexGrow: f.EXCLUDED / total }} />
      </div>

      <div className="tabs" role="tablist" aria-label="Trials by verdict" onKeyDown={(e) => {
        const order = Object.keys(VERDICT) as Verdict[], d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
        if (!d) return;
        const next = order[(order.indexOf(tab) + d + order.length) % order.length];
        setTab(next); setLimit(PAGE);
        (e.currentTarget.querySelector(`[data-v="${next}"]`) as HTMLElement)?.focus();
      }}>
        {(Object.keys(VERDICT) as Verdict[]).map((v) => (
          <button key={v} data-v={v} role="tab" aria-selected={tab === v} tabIndex={tab === v ? 0 : -1} className={`tab ${VERDICT[v].tone}`} onClick={() => { setTab(v); setLimit(PAGE); }}>
            <OutcomeIcon outcome={v} size={16} />{VERDICT[v].label}<span className="count">{nf(f[v])}</span>
          </button>
        ))}
      </div>
      <div className="filterbar">
        <input className="input" type="search" placeholder="Filter by title or NCT number" aria-label="Filter trials" value={filter} onChange={(e) => setFilter(e.target.value)} />
        <span style={{ flex: 1 }} />
        <button className="btn btn-quiet" onClick={onPrint}><Printer size={16} /> Print discussion sheet</button>
      </div>

      {rows.length === 0 ? (
        <div className="empty">
          {f.nearby === 0 && onWiden ? (
            <><h3>No open sites within {nf(radius ?? 0)} km</h3><p>Trials may still be running further away.</p><button className="btn btn-primary" onClick={onWiden}>Search anywhere</button></>
          ) : tab === "LIKELY_ELIGIBLE" ? (
            <><h3>No clear matches yet</h3><p>Answer the questions on the right. Each answer settles trials that are waiting on that fact.</p></>
          ) : <><h3>Nothing here</h3><p>{filter ? "No trial in this group matches the filter." : "No trial falls in this group for this profile."}</p></>}
        </div>
      ) : (
        <ul className="list">
          {rows.slice(0, limit).map((t) => <Row key={t.nct_id} t={t} flash={flashIds.has(t.nct_id)} onOpen={() => onOpen(t.nct_id)} />)}
        </ul>
      )}
      {rows.length > limit && <button className="btn btn-quiet more" onClick={() => setLimit((l) => l + PAGE)}>Show {Math.min(PAGE, rows.length - limit)} more of {nf(rows.length - limit)}</button>}

      <p className="disclaimer">
        TrialPath helps prepare a conversation with an oncologist. It is not medical advice. "Likely eligible" means every rule we could read is met; many criteria are free text, and the trial team decides eligibility.
      </p>
      <CypherLog log={result.cypher} />
    </div>
  );
}
