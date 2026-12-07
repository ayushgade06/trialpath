// Three-valued criterion logic and trial verdicts. 1:1 port of trialpath/verdict.py; both run tests/vectors/verdict_cases.json.
export type Outcome = "SATISFIED" | "VIOLATED" | "UNKNOWN";
export type Verdict = "LIKELY_ELIGIBLE" | "NEEDS_INFO" | "EXCLUDED";
export interface RuleRow {
  rule: string;
  params: Record<string, any> & { confidence: number };
  target: string;
  fact: Record<string, any> | null;
  path?: string[] | null;
}
export const EXCLUDE_MIN_CONFIDENCE = 0.8;

const statusMatch = (required: string, actual: string, target: string) =>
  required === actual || (target === "HER2" && required === "negative" && actual === "low");

export function ruleOutcome(row: RuleRow): Outcome {
  const p = row.params ?? {}, fact = row.fact;
  if (row.rule === "EXCLUDES_PRIOR") return row.path ? "VIOLATED" : "SATISFIED";
  if (row.rule === "REQUIRES_PRIOR") return row.path ? "SATISFIED" : "VIOLATED";
  if (fact == null) return "UNKNOWN";
  switch (row.rule) {
    case "REQUIRES_BIOMARKER":
      if (p.threshold != null) {
        if (fact.status === "negative") return "VIOLATED";
        if (fact.value == null) return "UNKNOWN";
        return fact.value >= p.threshold ? "SATISFIED" : "VIOLATED";
      }
      return statusMatch(p.status, fact.status, row.target) ? "SATISFIED" : "VIOLATED";
    case "EXCLUDES_BIOMARKER":
      return statusMatch(p.status, fact.status, row.target) ? "VIOLATED" : "SATISFIED";
    case "CONSTRAINS": {
      const v = fact.value;
      if (v == null) return "UNKNOWN";
      if ((p.min != null && v < p.min) || (p.max != null && v > p.max)) return "VIOLATED";
      return "SATISFIED";
    }
    case "EXCLUDES_STATE":
      if (fact.value === "none") return "SATISFIED";
      return fact.value === "active" || p.value === "any" ? "VIOLATED" : "SATISFIED";
    case "REQUIRES_STATE":
      return fact.value === p.value ? "SATISFIED" : "VIOLATED";
  }
  return "UNKNOWN";
}

export function criterionOutcome(rows: RuleRow[]): [Outcome, number] {
  const outcomes: [Outcome, number][] = [];
  const priorReq = rows.filter((r) => r.rule === "REQUIRES_PRIOR");
  if (priorReq.length)
    outcomes.push([priorReq.some((r) => r.path) ? "SATISFIED" : "VIOLATED", Math.max(...priorReq.map((r) => r.params.confidence))]);
  for (const r of rows) if (r.rule !== "REQUIRES_PRIOR") outcomes.push([ruleOutcome(r), r.params.confidence]);
  const viol = outcomes.filter(([o]) => o === "VIOLATED").map(([, c]) => c);
  const maxConf = Math.max(...outcomes.map(([, c]) => c));
  if (viol.some((c) => c >= EXCLUDE_MIN_CONFIDENCE)) return ["VIOLATED", Math.max(...viol)];
  if (viol.length || outcomes.some(([o]) => o === "UNKNOWN")) return ["UNKNOWN", maxConf];
  return ["SATISFIED", maxConf];
}

export const isFitRule = (r: RuleRow) =>
  r.rule === "REQUIRES_BIOMARKER" || (r.rule === "REQUIRES_STATE" && r.target === "Disease setting");

export function trialVerdict(outcomes: Outcome[], fit: boolean): Verdict {
  if (outcomes.includes("VIOLATED")) return "EXCLUDED";
  if (outcomes.includes("UNKNOWN") || !fit) return "NEEDS_INFO";
  return "LIKELY_ELIGIBLE";
}
