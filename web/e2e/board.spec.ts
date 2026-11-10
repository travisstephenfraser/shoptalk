// The board in both modes over the seeded board (app/testing_app.py seed): sign-in, the feed and its
// filters, a Lead OK thread with its note, the high-severity notice, posting from a NONE, answering,
// and the lead's approve. Board text is coworkers' notes: it is never styled as document guidance.

import { expect, test } from "@playwright/test";
import {
  BEARING, PLUGS, TARN,
  ask, expectButtonGeometry, expectClean, expectNoRed, expectTags, open, shot, signIn, style, token, typeMode,
  type Mode,
} from "./helpers";

const FLUSH = "Do we flush brake fluid on every pad job?";
const WARNING_LIGHT = "Is it OK to drive the Larch pickup with the brake warning light on?";
const JORDAN = "4417";
const DANA = "5120";

for (const mode of ["team", "session"] as Mode[]) {
  test.describe(`${mode} mode board`, () => {
    test("sign-in lists the fictional roster", async ({ page }, info) => {
      await open(page, mode);
      await page.getByRole("tab", { name: /^Board/ }).click();
      const people = page.getByRole("group", { name: "People on the roster" }).getByRole("button");
      await expect(people).toHaveCount(4);
      await expect(page.getByText("Pilot roles are simulated")).toBeVisible();
      await expectClean(page);
      await expectButtonGeometry(page);
      await shot(page, info, `${mode}-board-signin`);
    });

    test("feed: Open first, Answered shows the Lead OK post, every card the same", async ({ page }, info) => {
      await open(page, mode);
      await signIn(page, JORDAN);
      const cards = page.locator(".st-card");
      await expect(cards.filter({ hasText: BEARING })).toBeVisible();
      await expect(cards.filter({ hasText: WARNING_LIGHT })).toBeVisible();
      await expect(cards.filter({ hasText: FLUSH })).toHaveCount(0);
      await expectTags(page);
      await expectClean(page);
      await expectNoRed(page);
      await shot(page, info, `${mode}-board-feed-open`);

      await page.getByRole("button", { name: "Answered", exact: true }).click();
      const flush = cards.filter({ hasText: FLUSH });
      await expect(flush).toBeVisible();
      await expect(flush.locator(".st-tag.is-lead")).toHaveText("Lead OK");
      expect(await flush.locator(".st-tag.is-lead").evaluate((e) => getComputedStyle(e).backgroundColor)).toBe(await token(page, "--signal"));
      // The answer count: an italic, starred footer.
      const count = flush.locator(".st-card-count");
      await expect(count).toHaveText(/^\*2 answers$/);
      expect(await count.evaluate((e) => getComputedStyle(e).fontStyle)).toBe("italic");
      for (const c of await page.locator(".st-card-count").all()) {
        await expect(c).toHaveText(/^\*\d+ answers?$/);
        expect(await c.evaluate((e) => getComputedStyle(e).fontStyle)).toBe("italic");
      }
      // Cards share one layout: same left edge and width.
      const boxes = await cards.evaluateAll((els) => els.map((e) => e.getBoundingClientRect()).map((r) => [r.left, r.width]));
      for (const b of boxes) expect(b).toEqual(boxes[0]);
      await expectTags(page);
      await expectClean(page);
      await shot(page, info, `${mode}-board-feed-answered`);
    });

    test("a Lead OK thread: approved answer first, yellow outline, note provenance", async ({ page }, info) => {
      await open(page, mode);
      await signIn(page, JORDAN);
      await page.getByRole("button", { name: "Answered", exact: true }).click();
      await page.locator(".st-card", { hasText: FLUSH }).click();
      await expect(page.getByRole("heading", { name: FLUSH })).toBeVisible();
      const answers = page.locator(".st-answer");
      await expect(answers).toHaveCount(2);
      const lead = answers.first();
      await expect(lead).toHaveClass(/is-lead/);
      await expect(lead.locator(".st-tag.is-lead")).toHaveText("Lead OK");
      const edge = await token(page, "--signal-edge");
      for (const side of ["top", "right", "bottom", "left"]) {
        expect(await lead.evaluate((e, s) => getComputedStyle(e).getPropertyValue(`border-${s}-color`), side)).toBe(edge);
      }
      await expect(lead.locator(".note")).toContainText("Ask never uses it.");
      await expect(lead.locator(".note .st-status.is-board")).toHaveText("Simulated roles");
      // Board text is never document guidance: no stripes, no hero number, no safety label.
      await expect(page.locator(".thread .st-panel.is-signal, .thread .st-hero-number, .thread .st-status.is-safety")).toHaveCount(0);
      await expectTags(page);
      await expectButtonGeometry(page);
      await expectClean(page);
      await expectNoRed(page);
      await shot(page, info, `${mode}-board-thread-lead-ok`);
    });

    test("the high-severity notice is orange, not a safety rule", async ({ page }, info) => {
      await open(page, mode);
      await signIn(page, JORDAN);
      await page.locator(".st-card", { hasText: WARNING_LIGHT }).click();
      const gate = page.locator(".gate.st-panel.is-caution");
      await expect(gate).toContainText("ShopTalk doesn't use them in Ask.");
      expect(await style(page, ".gate.st-panel.is-caution", "border-top-color")).toBe(await token(page, "--caution"));
      const high = page.locator(".thread .st-tag.is-high");
      expect(await high.evaluate((e) => getComputedStyle(e).color)).toBe(await token(page, "--caution"));
      await expectClean(page);
      await expectNoRed(page);
      await shot(page, info, `${mode}-board-thread-high`);
    });

    test("post from a NONE, then the post is found identical", async ({ page }, info) => {
      await open(page, mode);
      await signIn(page, JORDAN);
      await page.getByRole("tab", { name: "Ask" }).click();
      await typeMode(page);
      // Team mode posts a fresh question; session mode posts the scripted spark-plug line.
      const question = mode === "team" ? `Does the Tarn sedan use a crush washer on the cooler line? ${test.info().project.name}` : PLUGS;
      await ask(page, mode, mode === "team" ? question : PLUGS, null);
      await page.getByRole("button", { name: "Post to board" }).click();
      await expect(page.getByRole("heading", { name: "Post to board" })).toBeVisible();
      await expect(page.getByLabel("Your question")).toHaveValue(question);
      await expectButtonGeometry(page);
      await expectClean(page);
      await shot(page, info, `${mode}-board-confirm`);
      await page.getByRole("button", { name: "Post", exact: true }).click();
      await expect(page.getByRole("heading", { name: "Posted to the board" })).toBeVisible();
      await expectTags(page);
      await expectButtonGeometry(page);
      await expectClean(page);
      await shot(page, info, `${mode}-board-posted`);
      await page.getByRole("button", { name: "Back to job" }).click();
      // The answer this came from now points at the post instead of offering a second one.
      await expect(page.getByRole("button", { name: "Open on board" })).toBeVisible();
    });

    test("answer a question, and a lead approves it", async ({ page }) => {
      await open(page, mode);
      await signIn(page, JORDAN);
      await page.locator(".st-card", { hasText: BEARING }).first().click();
      const box = page.getByRole("textbox", { name: "Your answer" });
      if (mode === "team") {
        await box.fill(`Check the hub nut spec in the service binder (${test.info().project.name}).`);
      } else {
        await box.fill("free text is off-script");
        await page.getByRole("button", { name: "Send answer" }).click();
        await expect(page.getByText("That wasn't one of the scripted lines.")).toBeVisible();
        await page.getByRole("group", { name: "Scripted lines" }).getByRole("button").first().click();
      }
      await page.getByRole("button", { name: "Send answer" }).click();
      await expect(page.locator(".st-answer").last()).toBeVisible();
      const mine = page.locator(".st-answer", { hasText: "Jordan R." }).last();
      await expect(mine).toBeVisible();

      await page.getByRole("button", { name: "Switch person" }).click();
      await signIn(page, DANA);
      // Answered now, so it has left the Open feed.
      await page.getByRole("button", { name: "Answered", exact: true }).click();
      await page.locator(".st-card", { hasText: BEARING }).first().click();
      const theirs = page.locator(".st-answer", { hasText: "Jordan R." }).last();
      await theirs.getByRole("button", { name: "Approve" }).click();
      await expect(page.locator(".st-answer").first()).toHaveClass(/is-lead/);
      await expectButtonGeometry(page);
      await expectClean(page);
    });
  });
}

test("Ask's identical pointer opens that thread after sign-in", async ({ page }) => {
  await open(page, "team");
  await typeMode(page);
  await ask(page, "team", BEARING, TARN);
  await page.getByRole("button", { name: "Open on board" }).click();
  await page.getByRole("group", { name: "People on the roster" }).getByRole("button", { name: /ID 4417/ }).click();
  await page.getByRole("button", { name: "Look up" }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("heading", { name: BEARING })).toBeVisible();
});
