// Docs in both modes: home (search, vehicle chips, system tiles), a system's documents, an outline
// with the board note kept in its own block, a passage, and search results.

import { expect, test } from "@playwright/test";
import { APPROVED, expectButtonGeometry, expectClean, expectNoRed, open, shot, style, token, type Mode } from "./helpers";

for (const mode of ["team", "session"] as Mode[]) {
  test.describe(`${mode} mode docs`, () => {
    test("home, a system, an outline with its board note, and a passage", async ({ page }, info) => {
      await open(page, mode);
      await page.getByRole("tab", { name: "Docs" }).click();
      const tiles = page.locator(".st-tile");
      await expect(tiles.first()).toBeVisible();
      const safety = page.locator(".st-tile.is-safety");
      await expect(safety).toHaveCount(1);
      const edge = await token(page, "--signal-edge");
      for (const side of ["top", "right", "bottom", "left"]) {
        expect(await safety.evaluate((e, s) => getComputedStyle(e).getPropertyValue(`border-${s}-color`), side)).toBe(edge);
      }
      await expectClean(page);
      await expectNoRed(page);
      await shot(page, info, `${mode}-docs-home`);

      await tiles.filter({ hasText: "Brakes" }).click();
      await expect(page.getByRole("heading", { name: "Brakes" })).toBeVisible();
      await expectClean(page);
      await shot(page, info, `${mode}-docs-system`);

      await page.getByRole("button", { name: /Front brake pad replacement/ }).first().click();
      await expect(page.getByRole("heading", { name: "Front brake pad replacement" })).toBeVisible();
      const block = page.getByRole("region", { name: "Added from the board" });
      await expect(block).toContainText(APPROVED);
      await expect(block).toContainText("Not part of the document. Ask never uses it.");
      await expect(block.locator(".st-status.is-board")).toHaveText("Simulated roles");
      // The note is not styled as document text: no stripes, no section label inside the block.
      await expect(block.locator(".st-panel, .st-type")).toHaveCount(0);
      expect(await style(page, ".board-block", "border-top-style")).toBe("dashed");
      await expectButtonGeometry(page);
      await expectClean(page);
      await expectNoRed(page);
      await shot(page, info, `${mode}-docs-outline-note`);

      await page.locator(".toc .row").filter({ hasText: "5. Fit new pads and torque" }).click();
      await expect(page.locator(".passage-body")).toContainText("Tighten the front caliper bracket bolts to 79 ft-lb.");
      await expect(page.locator(".passage .synth")).toHaveText("Synthetic test document · invented values");
      await expectButtonGeometry(page);
      await expectClean(page);
      await shot(page, info, `${mode}-docs-passage`);
    });

    test("contacts: the directory and who to call on a system page", async ({ page }, info) => {
      await open(page, mode);
      await page.getByRole("tab", { name: "Docs" }).click();
      await page.getByRole("button", { name: /Contacts · who to call/ }).click();
      await expect(page.getByRole("heading", { name: "Contacts" })).toBeVisible();
      await expect(page.getByText("Synthetic contacts")).toBeVisible();
      await expect(page.locator(".contact").filter({ hasText: "555-01" }).first()).toBeVisible();
      await expect(page.locator('a[href^="tel:"]')).toHaveCount(0);
      await expectClean(page);
      await expectNoRed(page);
      await shot(page, info, `${mode}-docs-contacts`);

      await page.getByRole("button", { name: "‹ Docs" }).click();
      await page.locator(".st-tile").filter({ hasText: "Brakes" }).click();
      await expect(page.getByRole("heading", { name: "Who to call" })).toBeVisible();
      await expect(page.getByRole("region", { name: "Who to call" }).getByText("Synthetic contacts")).toBeVisible();
      await expectClean(page);
      await expectNoRed(page);
      await shot(page, info, `${mode}-docs-system-contacts`);
    });

    test("search finds passages", async ({ page }, info) => {
      await open(page, mode);
      await page.getByRole("tab", { name: "Docs" }).click();
      await page.getByRole("searchbox", { name: "Search the documents" }).fill("lug nuts");
      await page.getByRole("searchbox", { name: "Search the documents" }).press("Enter");
      await expect(page.locator(".search .hit").first()).toBeVisible();
      await expect(page.locator(".search .hit").filter({ hasText: "lug nuts" }).first()).toBeVisible();
      await expectClean(page);
      await expectNoRed(page);
      await shot(page, info, `${mode}-docs-search`);
    });

    test("search says what a crew word was searched as", async ({ page }, info) => {
      await open(page, mode);
      await page.getByRole("tab", { name: "Docs" }).click();
      await page.getByRole("searchbox", { name: "Search the documents" }).fill("brake juice");
      await page.getByRole("searchbox", { name: "Search the documents" }).press("Enter");
      await expect(page.locator(".search .searched-for")).toHaveText('Searched for "juice" as: fluid');
      await expect(page.locator(".search .hit").filter({ hasText: /brake fluid flush/i }).first()).toBeVisible();
      await expectClean(page);
      await expectNoRed(page);
      await shot(page, info, `${mode}-docs-search-crew-word`);
    });
  });
}
