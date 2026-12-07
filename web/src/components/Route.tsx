// The evidence path drawn as a route: patient → drug → class ← trial rule. Every verdict has one.
import type { RuleRow, Outcome } from "../lib/verdict";
import { Fragment } from "react";

const tone: Record<Outcome, string> = { VIOLATED: "no", UNKNOWN: "ask", SATISFIED: "ok" };

function critLabel(id: string) {
  const m = /-([IE])(\d+)$/.exec(id);
  return m ? `${m[1] === "I" ? "Inclusion" : "Exclusion"} rule ${m[2]}` : id;
}

type Stop = { name: string; kind: string };
type Leg = { label: string; dir: "fwd" | "back"; broken?: boolean };

function Line({ stops, legs, outcome, summary }: { stops: Stop[]; legs: Leg[]; outcome: Outcome; summary: string }) {
  return (
    <div className={`route ${tone[outcome]}`} role="img" aria-label={summary}>
      {stops.map((s, i) => (
        <Fragment key={i}>
          {i > 0 && (
            <span className={`leg ${legs[i - 1].dir} ${legs[i - 1].broken ? "broken" : ""}`} aria-hidden>
              <span className="leg-label">{legs[i - 1].label}</span>
            </span>
          )}
          <span className={`stop ${i === 0 ? "first" : ""} ${i === stops.length - 1 ? "last" : ""}`} aria-hidden>
            <span className="dot" />
            <span className="name">{s.name}</span>
            <span className="kind">{s.kind}</span>
          </span>
        </Fragment>
      ))}
    </div>
  );
}

const fmtWant = (r: RuleRow) => {
  const p = r.params;
  if (p.threshold != null) return `≥ ${p.threshold}%`;
  if (p.status) return p.status;
  if (p.value) return String(p.value).replace("_", " ");
  return [p.min != null && `at least ${p.min}`, p.max != null && `at most ${p.max}`].filter(Boolean).join(", ");
};
const fmtHave = (r: RuleRow) => {
  const f = r.fact;
  if (!f) return "not given";
  return [f.status, f.value].filter((x) => x != null).map((x) => String(x).replace("_", " ")).join(" · ");
};

export function Route({ rule, crit, outcome }: { rule: RuleRow; crit: string; outcome: Outcome }) {
  if (rule.path) {
    // graph path: patient → drug → (class →)* ← criterion
    const p = rule.path;
    const stops: Stop[] = p.map((name, i) =>
      i === 0 ? { name: "This patient", kind: "profile" }
      : i === p.length - 1 ? { name: critLabel(name), kind: "trial rule" }
      : { name, kind: i === 1 ? "drug taken" : "drug class" });
    const verb = rule.rule === "EXCLUDES_PRIOR" ? "excludes" : "requires";
    const legs: Leg[] = p.slice(1).map((_, i) =>
      i === 0 ? { label: "received", dir: "fwd" } : i === p.length - 2 ? { label: verb, dir: "back" } : { label: "is a", dir: "fwd" });
    const summary = `${stops.map((s) => s.name).join(", ")}: the trial ${verb} prior ${rule.target}.`;
    return <Line stops={stops} legs={legs} outcome={outcome} summary={summary} />;
  }
  if (rule.rule === "REQUIRES_PRIOR" || rule.rule === "EXCLUDES_PRIOR") {
    const verb = rule.rule === "REQUIRES_PRIOR" ? "requires" : "excludes";
    const stops: Stop[] = [{ name: "This patient", kind: "profile" }, { name: rule.target, kind: "drug or class" }, { name: critLabel(crit), kind: "trial rule" }];
    const summary = `No drug on the profile reaches ${rule.target}; the trial ${verb} it.`;
    return <Line stops={stops} legs={[{ label: "no path", dir: "fwd", broken: true }, { label: verb, dir: "back" }]} outcome={outcome} summary={summary} />;
  }
  const want = fmtWant(rule), have = fmtHave(rule);
  const verb = rule.rule.startsWith("EXCLUDES") ? "excludes" : rule.rule === "CONSTRAINS" ? "allows" : "requires";
  const stops: Stop[] = [
    { name: have, kind: "on the profile" },
    { name: rule.target, kind: rule.target === "Disease setting" || rule.target.includes("ECOG") || rule.target.includes("lines") ? "fact" : "biomarker" },
    { name: `${verb} ${want}`, kind: critLabel(crit) },
  ];
  const summary = `Profile: ${rule.target} ${have}. The trial ${verb} ${want}.`;
  return <Line stops={stops} legs={[{ label: "has", dir: "fwd", broken: !rule.fact }, { label: verb, dir: "back" }]} outcome={outcome} summary={summary} />;
}
