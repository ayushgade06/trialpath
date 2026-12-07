// Phone width: one pane at a time, nothing wider than the screen.
import { test, expect } from "@playwright/test";

test.use({ viewport: { width: 390, height: 844 } });

test("mobile layout", async ({ page }, info) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("trials look open to this patient");
  const overflow = () => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(await overflow()).toBeLessThanOrEqual(0);
  await page.screenshot({ path: info.outputPath("results.png") });

  await page.getByRole("tab", { name: "Profile" }).click();
  await expect(page.getByLabel("Diagnosis")).toBeVisible();
  expect(await overflow()).toBeLessThanOrEqual(0);
  await page.screenshot({ path: info.outputPath("profile.png") });

  await page.getByRole("tab", { name: "Trials" }).click();
  await page.locator("button.trow").first().click();
  await expect(page.getByRole("dialog").getByText("Why this verdict")).toBeVisible();
  await page.waitForTimeout(400); // let the slide-in finish
  await page.screenshot({ path: info.outputPath("drawer.png") });
});
