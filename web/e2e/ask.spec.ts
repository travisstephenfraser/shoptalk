// Every answer state, in team mode (typed free text) and session mode (scripted lines), through the
// real routes and pipeline over the fakes. Each state checks its words, its colour roles against the
// live tokens (yellow = definitive, orange = not definitive, red = outage only), the button and tag
// geometry, and the absence of overflow and edge accents; then it saves a screenshot.

import { expect, test, type Page } from "@playwright/test";
import {
  BEARING, FRONT, JACK, LARCH, LUGS, PLUGS, REAR, STEPS, TARN, UNMATCHED,
  ask, expectButtonGeometry, expectClean, expectNoRed, expectTags, open, shot, style, token, typeMode,
  type Mode,
} from "./helpers";

type Check = (page: Page) => Promise<void>;

const definitive: Check = async (page) => {
  // A PASS answer with one checked value shows it as the hero (answer.ts heroValue).
  await expect(page.locator(".st-hero-number")).toBeVisible();
  expect(await style(page, ".st-hero-number", "color")).toBe(await token(page, "--signal-text"));
  expect(await style(page, ".st-hero-line", "color")).toBe(await token(page, "--ink"));
  expect(await style(page, ".answer .st-source u", "color")).toBe(await token(page, "--link"));
  await expect(page.locator(".st-status")).toHaveCount(0);
  await expect(page.getByText("Invented test value").first()).toBeVisible();
};
const caution = (title: string): Check => async (page) => {
  const label = page.locator(".answer > .st-status.is-caution");
  await expect(label).toHaveText(title);
  expect(await style(page, ".answer > .st-status.is-caution", "color")).toBe(await token(page, "--caution"));
  expect(await style(page, ".answer > .st-status.is-caution", "background-color")).toBe(await token(page, "--caution-soft"));
};

interface State {
  name: string;
  text: string;
  vehicle: string | null;
  modes: Mode[];
  check: Check;
}

const STATES: State[] = [
  {
    name: "pass", text: REAR, vehicle: TARN, modes: ["team", "session"],
    check: async (page) => {
      await definitive(page);
      await expect(page.locator(".st-hero-line")).toHaveText("Tighten the rear caliper bracket bolts to 58 ft-lb.");
    },
  },
  {
    name: "pass-front", text: FRONT, vehicle: TARN, modes: ["team", "session"],
    check: async (page) => {
      await definitive(page);
      // Warnings from the same document: yellow striped panels, the definitive role.
      const warning = page.locator(".st-panel.is-signal").first();
      await expect(warning).toContainText("Warning");
      expect(await style(page, ".st-panel.is-signal", "border-top-color")).toBe(await token(page, "--signal-edge"));
      expect(await style(page, ".st-panel.is-signal strong", "color")).toBe(await token(page, "--signal-text"));
    },
  },
  {
    name: "chooser-vehicle", text: FRONT, vehicle: null, modes: ["team", "session"],
    check: async (page) => {
      await expect(page.getByRole("heading", { name: "Which vehicle are you on?" })).toBeVisible();
      await expect(page.locator(".chooser .st-tile")).toHaveCount(2);
    },
  },
  {
    name: "chooser-job", text: LUGS, vehicle: null, modes: ["team", "session"],
    check: async (page) => {
      await expect(page.locator(".chooser .st-tile")).toHaveCount(4);
      await expect(page.locator(".chooser-q")).toBeVisible();
    },
  },
  {
    name: "quoted-hazard", text: JACK, vehicle: TARN, modes: ["team", "session"],
    check: async (page) => {
      await expect(page.locator(".answer > .st-status.is-safety")).toContainText("Safety rule · read word for word");
      expect(await style(page, ".answer > .st-status.is-safety", "background-color")).toBe(await token(page, "--signal"));
      expect(await style(page, ".answer > .st-status.is-safety", "color")).toBe(await token(page, "--on-signal"));
      await expect(page.locator(".st-panel.is-signal").first()).toContainText("Set jack stands on flat concrete.");
      expect(await style(page, ".st-panel.is-signal", "border-top-color")).toBe(await token(page, "--signal-edge"));
    },
  },
  {
    name: "quoted-steps", text: STEPS, vehicle: TARN, modes: ["team"],
    check: async (page) => {
      await expect(page.locator(".answer > .st-status.is-safety")).toHaveText("Steps from the document, word for word");
      expect(await style(page, ".answer > .st-status.is-safety", "background-color")).toBe(await token(page, "--signal"));
      await expect(page.locator("ol.steps li")).toHaveCount(6);
    },
  },
  {
    name: "fail", text: FRONT, vehicle: LARCH, modes: ["team", "session"],
    check: async (page) => {
      await caution("Unconfirmed · closest passage")(page);
      expect(await style(page, ".st-panel.is-caution", "border-top-color")).toBe(await token(page, "--caution"));
      await expect(page.getByText("Couldn't confirm a short answer, so here's the passage itself.")).toBeVisible();
    },
  },
  {
    name: "none", text: UNMATCHED, vehicle: null, modes: ["team"],
    check: async (page) => {
      await caution("Not in your shop's documents")(page);
      await expect(page.getByRole("button", { name: "Post to board" })).toBeVisible();
      await expect(page.getByRole("button", { name: "Browse docs" })).toBeVisible();
    },
  },
  {
    name: "none-unanswered", text: PLUGS, vehicle: null, modes: ["team", "session"],
    check: async (page) => {
      await caution("Not in your shop's documents")(page);
      await expect(page.locator(".pointer")).toHaveCount(0);
    },
  },
  {
    name: "none-identical", text: BEARING, vehicle: TARN, modes: ["team", "session"],
    check: async (page) => {
      await caution("Not in your shop's documents")(page);
      await expect(page.locator(".pointer .st-status.is-board")).toHaveText("On the board · no answer yet");
      await expect(page.getByRole("button", { name: "Open on board" })).toBeVisible();
      await expect(page.getByRole("button", { name: "Post to board" })).toHaveCount(0);
    },
  },
  {
    name: "none-related", text: PLUGS, vehicle: TARN, modes: ["team", "session"],
    check: async (page) => {
      await caution("Not in your shop's documents")(page);
      await expect(page.getByText("A related question is on the board")).toBeVisible();
      await expect(page.getByRole("button", { name: "View thread" })).toBeVisible();
      await expect(page.getByRole("button", { name: "Post to board" })).toBeVisible();
    },
  },
  {
    name: "error", text: PLUGS, vehicle: LARCH, modes: ["team", "session"],
    check: async (page) => {
      const label = page.locator(".answer > .st-status.is-danger");
      await expect(label).toHaveText("Couldn't reach the answer service");
      expect(await style(page, ".answer > .st-status.is-danger", "color")).toBe(await token(page, "--danger"));
      await expect(page.getByRole("button", { name: "Ask again" })).toBeVisible();
    },
  },
];

for (const mode of ["team", "session"] as Mode[]) {
  test.describe(`${mode} mode answers`, () => {
    for (const s of STATES.filter((x) => x.modes.includes(mode))) {
      test(s.name, async ({ page }, info) => {
        await open(page, mode);
        await typeMode(page);
        await ask(page, mode, s.text, s.vehicle);
        await expect(page.locator(".st-heard").first()).toContainText(s.text);
        await s.check(page);
        if (s.name !== "error") await expectNoRed(page);
        await expectClean(page);
        await expectTags(page);
        if (await page.locator(".answer .st-actions").count()) await expectButtonGeometry(page);
        await shot(page, info, `${mode}-ask-${s.name}`);
      });
    }

    test("network failure is the outage screen, and the question is kept", async ({ page }, info) => {
      await open(page, mode);
      await typeMode(page);
      await page.route("**/api/ask", (route) => route.abort("connectionrefused"));
      await ask(page, mode, REAR, TARN);
      await expect(page.locator(".answer > .st-status.is-danger")).toHaveText("Couldn't reach the answer service");
      await expect(page.getByText("Your question is kept.")).toBeVisible();
      await expectClean(page);
      await expectButtonGeometry(page);
      await shot(page, info, `${mode}-ask-error-network`);
      await page.unroute("**/api/ask");
      await page.getByRole("button", { name: "Ask again" }).click();
      await expect(page.locator(".st-hero-line")).toHaveText("Tighten the rear caliper bracket bolts to 58 ft-lb.");
    });

    test("a vehicle tile in the chooser re-asks for that vehicle", async ({ page }) => {
      await open(page, mode);
      await typeMode(page);
      await ask(page, mode, FRONT, null);
      await page.locator(".chooser .st-tile", { hasText: "Tarn sedan" }).click();
      await expect(page.locator(".st-hero-line")).toHaveText("Tighten the front caliper bracket bolts to 79 ft-lb.");
      await expect(page.getByRole("button", { name: "Vehicle: Tarn sedan" })).toBeVisible();
    });

    test("history keeps each answer", async ({ page }, info) => {
      await open(page, mode);
      await typeMode(page);
      await ask(page, mode, REAR, TARN);
      await ask(page, mode, BEARING, TARN);
      await page.getByRole("button", { name: "History · 2" }).click();
      const rows = page.locator(".st-history");
      await expect(rows).toHaveCount(2);
      await expect(rows.first()).toContainText(BEARING);
      await expectClean(page);
      await shot(page, info, `${mode}-ask-history`);
      // A row reopens its stored answer from the keyboard, with no new Ask.
      let asked = 0;
      page.on("request", (r) => void (r.url().includes("/api/ask") && asked++));
      await rows.nth(1).locator("button.open").focus();
      await page.keyboard.press("Enter");
      await expect(rows).toHaveCount(0);
      await expect(page.locator(".st-hero-line")).toHaveText("Tighten the rear caliper bracket bolts to 58 ft-lb.");
      expect(asked).toBe(0);
    });
  });
}

test("session mode refuses a typed line that is not in the script", async ({ page }, info) => {
  await open(page, "session");
  await typeMode(page);
  await page.getByRole("textbox", { name: "Question" }).fill("what's the oil capacity");
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await expect(page.getByText("Choose a scripted line", { exact: true })).toBeVisible();
  await expectClean(page);
  await shot(page, info, "session-ask-not-in-script");
});

test("a source link opens the passage with the cited span marked", async ({ page }, info) => {
  await open(page, "team");
  await typeMode(page);
  await ask(page, "team", REAR, TARN);
  await page.locator(".answer .st-source .link").first().click();
  await expect(page.locator(".passage-body mark")).toHaveText("Tighten the rear caliper bracket bolts to 58 ft-lb.");
  expect(await style(page, ".passage-body mark", "background-color")).toBe(await token(page, "--signal"));
  await expectClean(page);
  await shot(page, info, "team-docs-passage-cited");
});
