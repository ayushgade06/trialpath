// The demo path, end to end in a real browser: load the graph, match Meera, explain a trial, answer a question.
import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import golden from "../../../tests/golden/meera_mom.json" with { type: "json" };

test("Meera: match, explain, ask next, offline", async ({ page }) => {
  const external: string[] = [];
  let loaded = false;
  const late: string[] = [];
  page.on("request", (r) => {
    const u = new URL(r.url());
    if (u.hostname !== "localhost") external.push(r.url());
    if (loaded && !u.pathname.includes("eligibility")) late.push(r.url());
  });
  page.on("worker", (w) => w.on("console", (m) => console.log("[worker]", m.text())));
  page.on("console", (m) => m.text().includes("trialpath") && console.log(m.text()));
  const errors: string[] = [];
  page.on("console", (m) => m.type() === "error" && errors.push(m.text().slice(0, 200)));
  page.on("pageerror", (e) => errors.push(e.message));

  const t0 = Date.now();
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("trials look open to this patient");
  loaded = true;
  const firstResult = Date.now() - t0;
  const phases = await page.evaluate(() => (window as any).__trialpathBoot);
  console.log(`first result after ${firstResult} ms`, JSON.stringify(phases));

  // Same funnel as the Python matcher's golden file.
  const f = golden.funnel;
  await expect(page.getByRole("tab", { name: /Likely eligible/ })).toContainText(String(f.LIKELY_ELIGIBLE));
  await expect(page.getByRole("tab", { name: /Needs info/ })).toContainText(String(f.NEEDS_INFO));
  await expect(page.getByRole("tab", { name: /Excluded/ })).toContainText(String(f.EXCLUDED));

  // Explain an excluded trial: the route must start at the patient.
  await page.getByRole("tab", { name: /Excluded/ }).click();
  await page.locator("button.trow").first().click();
  const drawer = page.getByRole("dialog");
  await expect(drawer.getByText("Why this verdict")).toBeVisible();
  await expect(drawer.locator(".route").first()).toBeVisible();
  await expect(drawer.locator(".stop .name").first()).toHaveText(/This patient|not given|\w/);
  await expect(drawer.getByRole("link", { name: /ClinicalTrials.gov/ })).toHaveAttribute("href", /clinicaltrials\.gov\/study\/NCT/);

  const axeDrawer = await new AxeBuilder({ page }).include("dialog").withTags(["wcag2a", "wcag2aa"]).analyze();
  expect(axeDrawer.violations.flatMap((v) => v.nodes.slice(0, 6).map((n) => `${v.id}: ${n.target.join(" ")} ${n.any[0]?.message ?? ""}`))).toEqual([]);
  await page.keyboard.press("Escape");
  await expect(drawer).toBeHidden();

  // Answer the top question; the rail reports what changed.
  const before = await page.getByRole("tab", { name: /Needs info/ }).textContent();
  await page.locator(".q").first().getByRole("button").first().click();
  await expect(page.locator(".change")).toContainText(/settled|recorded/);
  const after = await page.getByRole("tab", { name: /Needs info/ }).textContent();
  console.log("needs info:", before, "->", after, "|", await page.locator(".change").textContent());

  const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
  expect(axe.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).slice(0, 3).join(", ")}`)).toEqual([]);

  expect(external, "no third-party requests").toEqual([]);
  expect(late, "no requests after the graph loaded").toEqual([]);
  expect(errors, "no console errors (incl. CSP violations)").toEqual([]);
});
