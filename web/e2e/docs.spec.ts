// Docs in both modes, opened from the header: the library (search, vehicle chips, system and sort),
// a document with the shop's approved notes in their own block, search into passage text, and a
// document's version history.

import { expect, test, type Page } from "@playwright/test";
import { APPROVED, TARN, expectClean, expectNoRed, open, shot, signIn, type Mode } from "./helpers";

const library = async (page: Page) => {
  await page.getByRole("button", { name: "Docs", exact: true }).click();
  const sheet = page.getByRole("dialog", { name: "Docs" });
  await expect(sheet.getByRole("heading", { name: "Docs" })).toBeVisible();
  return sheet;
};
const cards = (page: Page) => page.getByRole("dialog").locator("button.card");

for (const mode of ["team", "session"] as Mode[]) {
  test.describe(`${mode} mode docs`, () => {
    test("the library, a vehicle filter, and a document with its shop note", async ({ page }, info) => {
      await open(page, mode);
      const sheet = await library(page);
      const all = await cards(page).count();
      expect(all).toBeGreaterThan(4);
      await expectClean(page);
      await expectNoRed(page);
      await shot(page, info, `${mode}-docs-library`);

      await sheet.getByRole("group", { name: "Vehicle" }).getByRole("button", { name: TARN }).click();
      await expect(sheet.getByRole("group", { name: "Vehicle" }).getByRole("button", { name: TARN })).toHaveAttribute("aria-pressed", "true");
      const tarn = await cards(page).count();
      expect(tarn).toBeLessThan(all);
      for (const c of await cards(page).all()) await expect(c.locator(".status")).toContainText(TARN);
      await sheet.getByLabel("System").selectOption("Brakes");
      await expect(cards(page).filter({ hasText: "Front brake pad replacement" })).toHaveCount(1);
      const brakes = await cards(page).count();
      await expectClean(page);
      await shot(page, info, `${mode}-docs-filtered`);

      await cards(page).filter({ hasText: "Front brake pad replacement" }).click();
      const doc = page.getByRole("dialog");
      await expect(doc.getByRole("heading", { name: "Front brake pad replacement" })).toBeVisible();
      await expect(doc.locator(".synth")).toHaveText("Invented test values");
      await expect(doc.locator("ol.sections li").filter({ hasText: "Tighten the front caliper bracket bolts to 79 ft-lb." })).toHaveCount(1);
      // The approved note is in its own block, with who said it and who approved it, apart from the steps.
      const notes = doc.locator(".manual", { has: page.getByRole("heading", { name: "Shop notes" }) });
      await expect(notes).toContainText(APPROVED);
      await expect(notes).toContainText("approved by Dana M.");
      await expect(doc.locator("ol.sections")).not.toContainText(APPROVED);
      await expectClean(page);
      await expectNoRed(page);
      await shot(page, info, `${mode}-docs-doc-note`);

      // Back goes to the library with the filters kept.
      await page.locator(".sheet .back").click();
      await expect(cards(page)).toHaveCount(brakes);
    });

    test("search matches titles, and passage text through the server's search", async ({ page }, info) => {
      await open(page, mode);
      const sheet = await library(page);
      const box = sheet.getByRole("searchbox", { name: "Search docs" });
      await box.fill("lug nuts");
      // A passage match names the section it was found in.
      await expect(sheet.locator(".hit").first()).toBeVisible();
      await expect(sheet.locator(".hit").filter({ hasText: /lug nuts/i }).first()).toBeVisible();
      await expectClean(page);
      await expectNoRed(page);
      await shot(page, info, `${mode}-docs-search`);

      await box.fill("brake pad");
      const marked = sheet.locator(".card .q mark").first();
      await expect(marked).toHaveText(/brake pad/i);
      await box.fill("zzzz no such doc");
      await expect(sheet.getByText("No docs match")).toBeVisible();
      await sheet.getByRole("button", { name: "Clear" }).click();
      await expect(box).toHaveValue("");
    });

    test("version history: the note's version, read-only for a technician", async ({ page }, info) => {
      await open(page, mode);
      await signIn(page, "4417");
      await library(page);
      await cards(page).filter({ hasText: "Front brake pad replacement" }).filter({ hasText: TARN }).click();
      await page.getByRole("button", { name: "History" }).click();
      const history = page.getByRole("dialog");
      await expect(history.getByRole("heading", { name: "Version history" })).toBeVisible();
      await expect(history.locator(".chg.add")).toContainText(APPROVED);
      await expect(history.locator("button.ver").first()).toContainText("Current");
      await expect(history.getByRole("button", { name: "Restore this version" })).toHaveCount(0);
      await expectClean(page);
      await expectNoRed(page);
      await shot(page, info, `${mode}-docs-history`);
      await page.locator(".sheet .back").click();
      await expect(page.getByRole("dialog").getByRole("heading", { name: "Front brake pad replacement" })).toBeVisible();
    });
  });
}
