// Plain-language labels and answer options for the profile form and the "ask next" rail.
import type { Profile } from "./engine";
import meera from "../../../profiles/meera_mom.json";
import rahul from "../../../profiles/nsclc_egfr.json";
import ana from "../../../profiles/naive_tnbc.json";

export const PERSONAS: { id: string; profile: Profile; blurb: string }[] = [
  { id: "meera_mom", profile: meera as Profile, blurb: "61 · HER2+ metastatic breast cancer, after trastuzumab and T-DM1 · Pune" },
  { id: "nsclc_egfr", profile: rahul as Profile, blurb: "54 · EGFR+ lung cancer progressing on osimertinib · Mumbai" },
  { id: "naive_tnbc", profile: ana as Profile, blurb: "42 · newly diagnosed early triple-negative breast cancer · Boston" },
];

export type Answer = { label: string; apply: (p: Profile) => Profile };
const setBio = (name: string, v: string | { status: string; value: number }) => (p: Profile): Profile =>
  ({ ...p, biomarkers: { ...(p.biomarkers ?? {}), [name]: v } });
const set = (k: keyof Profile, v: unknown) => (p: Profile): Profile => ({ ...p, [k]: v });

export const BIOMARKERS: { name: string; label: string; options: [string, string][] }[] = [
  { name: "HER2", label: "HER2", options: [["positive", "Positive"], ["low", "Low"], ["negative", "Negative (0)"]] },
  { name: "Hormone receptor (ER/PR)", label: "ER / PR", options: [["positive", "Positive"], ["negative", "Negative"]] },
  { name: "EGFR mutation", label: "EGFR", options: [["positive", "Mutated"], ["negative", "Not mutated"]] },
  { name: "ALK rearrangement", label: "ALK", options: [["positive", "Rearranged"], ["negative", "Not"]] },
  { name: "ROS1 rearrangement", label: "ROS1", options: [["positive", "Rearranged"], ["negative", "Not"]] },
  { name: "KRAS G12C", label: "KRAS G12C", options: [["positive", "Present"], ["negative", "Absent"]] },
  { name: "BRCA1/2 mutation", label: "BRCA1/2", options: [["positive", "Mutated"], ["negative", "Not mutated"]] },
  { name: "PIK3CA mutation", label: "PIK3CA", options: [["positive", "Mutated"], ["negative", "Not mutated"]] },
  { name: "ESR1 mutation", label: "ESR1", options: [["positive", "Mutated"], ["negative", "Not mutated"]] },
];

/** For each concept the decisive-questions query can return: how to ask it, and the answers that update the profile. */
export const QUESTIONS: Record<string, { ask: string; why: string; answers: Answer[] }> = {
  "Brain metastases": {
    ask: "Has the cancer spread to the brain?", why: "Many trials exclude active brain metastases but accept treated, stable ones.",
    answers: [{ label: "No", apply: set("brain_mets", "none") }, { label: "Treated, stable", apply: set("brain_mets", "treated_stable") }, { label: "Active", apply: set("brain_mets", "active") }],
  },
  "Measurable disease (RECIST)": {
    ask: "Is there a tumour that can be measured on a scan?", why: "Most treatment trials need at least one lesion measurable by RECIST 1.1.",
    answers: [{ label: "Yes", apply: set("measurable", "yes") }, { label: "No", apply: set("measurable", "no") }],
  },
  "Disease setting": {
    ask: "Is the cancer early-stage or advanced?", why: "Early-stage trials test surgery-era treatment; advanced trials test what comes after.",
    answers: [{ label: "Early-stage", apply: set("setting", "early") }, { label: "Advanced / metastatic", apply: set("setting", "metastatic") }],
  },
  "ECOG performance status": {
    ask: "How much do symptoms limit daily life? (ECOG score)", why: "0 = fully active, 1 = light work only, 2 = up and about but can't work.",
    answers: [0, 1, 2, 3].map((n) => ({ label: String(n), apply: set("ecog", n) })),
  },
  "Prior lines of therapy": {
    ask: "How many lines of treatment for advanced disease so far?", why: "Trials often cap or require a number of earlier treatment lines.",
    answers: [0, 1, 2, 3, 4].map((n) => ({ label: n === 4 ? "4+" : String(n), apply: set("prior_lines", n) })),
  },
  "PD-L1 expression": {
    ask: "What was the PD-L1 score (TPS)?", why: "Some immunotherapy trials need PD-L1 at or above a threshold.",
    answers: [
      { label: "Under 1%", apply: setBio("PD-L1 expression", { status: "negative", value: 0 }) },
      { label: "1–49%", apply: setBio("PD-L1 expression", { status: "positive", value: 25 }) },
      { label: "50% or more", apply: setBio("PD-L1 expression", { status: "positive", value: 60 }) },
    ],
  },
};
for (const b of BIOMARKERS)
  QUESTIONS[b.name] ??= {
    ask: `What is the ${b.label} status?`, why: "A biomarker test result the trial lists as a requirement or exclusion.",
    answers: b.options.map(([v, label]) => ({ label, apply: setBio(b.name, v) })),
  };

export const VERDICT = {
  LIKELY_ELIGIBLE: { label: "Likely eligible", tone: "ok" },
  NEEDS_INFO: { label: "Needs info", tone: "ask" },
  EXCLUDED: { label: "Excluded", tone: "no" },
} as const;

export const RADII: [number | null, string][] = [[100, "100 km"], [300, "300 km"], [1000, "1,000 km"], [3000, "3,000 km"], [null, "Anywhere"]];

export const fmtKm = (km: number | null) => (km == null ? "No open site listed" : km < 1 ? "Same city" : `${Math.round(km).toLocaleString()} km`);
export const nf = (n: number) => n.toLocaleString();

export const KIND_OF_STOP: Record<string, string> = {
  patient: "this patient", Drug: "drug taken", DrugClass: "drug class", Criterion: "trial rule",
};
