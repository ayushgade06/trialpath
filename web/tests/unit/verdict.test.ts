import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { criterionOutcome, trialVerdict } from "../../src/lib/verdict";

const V = JSON.parse(readFileSync(new URL("../../../tests/vectors/verdict_cases.json", import.meta.url), "utf8"));

describe("shared verdict vectors (same file as tests/test_verdict.py)", () => {
  it.each(V.criteria.map((c: any) => [c.name, c]))("%s", (_n, c: any) => expect(criterionOutcome(c.rows)[0]).toBe(c.expected));
  it.each(V.verdicts.map((v: any) => [v.outcomes.join(",") || "empty", v]))("verdict %s", (_n, v: any) =>
    expect(trialVerdict(v.outcomes, v.fit)).toBe(v.expected));
});
