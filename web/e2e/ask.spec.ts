// Every answer state, in team mode (typed free text) and session mode (scripted lines), through the
// real routes and pipeline over the fakes. Each state checks its words, its colour roles against the
// live tokens (yellow = definitive, orange = not definitive, red = outage only), the touch targets,
// and the absence of overflow and edge accents; then it saves a screenshot.

import { expect, test, type Page } from "@playwright/test";
import {
  BEARING, FRONT, JACK, LARCH, LUGS, PLUGS, REAR, STEPS, TARN, UNMATCHED,
  ask, expectButtonGeometry, expectClean, expectNoRed, latest, open, shot, style, token, typeMode,
  type Mode,
} from "./helpers";

type Check = (page: Page) => Promise<void>;
const A = 'section[aria-label="Answer"]';
const MISS = 'section[aria-label="Not in the manuals"]';

const definitive: Check = async (page) => {
  // A PASS answer with one checked value shows it as the hero (answer.ts heroValue).
  await expect(page.locator(`${A} .hero`)).toBeVisible();
  expect(await style(page, `${A} .hero`, "color")).toBe(await token(page, "--signal"));
  expect(await style(page, `${A} .src`, "color")).toBe(await token(page, "--signal"));
  await expect(page.locator(`${A} .badge`)).toHaveCount(0);
  await expect(page.locator(`${A} .synth`)).toHaveText("Invented test value");
};
const badge = (title: string, role: "signal" | "caution"): Check => async (page) => {
  const label = page.locator(`${A} .badge`);
  await expect(label).toContainText(title);
  if (role === "signal") {
    expect(await style(page, `${A} .badge`, "background-color")).toBe(await token(page, "--signal"));
    expect(await style(page, `${A} .badge`, "color")).toBe(await token(page, "--on-signal"));
  } else {
    expect(await style(page, `${A} .badge`, "background-color")).toBe(await token(page, "--caution-soft"));
    expect(await style(page, `${A} .badge`, "color")).toBe(await token(page, "--caution"));
  }
};
const missed = (o: { related: boolean }): Check => async (page) => {
  await expect(page.locator(`${MISS} .badge`)).toHaveText("Not in the manuals");
  expect(await style(page, `${MISS} .badge`, "color")).toBe(await token(page, "--caution"));
  await expect(page.getByRole("button", { name: "Send to the shop" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Cancel", exact: true })).toBeVisible();
  await expect(page.getByText("A related question is already on the board")).toHaveCount(o.related ? 1 : 0);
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
      await expect(page.locator(`${A} .hero`)).toHaveText("58 ft-lb");
      await expect(page.locator(`${A} .detail`)).toHaveText("Tighten the rear caliper bracket bolts to 58 ft-lb.");
      await expect(page.locator(`${A} .for`)).toHaveText(`For the ${TARN}`);
    },
  },
  {
    name: "pass-front", text: FRONT, vehicle: TARN, modes: ["team", "session"],
    check: async (page) => {
      await definitive(page);
      // Warnings from the same document: yellow panels, the definitive role.
      const warning = page.locator(`${A} .panel.signal`).first();
      await expect(warning).toContainText("Warning");
      expect(await style(page, `${A} .panel.signal`, "border-top-color")).toBe(await token(page, "--signal"));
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
      await badge("Safety rule, read word for word", "signal")(page);
      await expect(page.locator(`${A} .panel.signal`).first()).toContainText("Set jack stands on flat concrete.");
      expect(await style(page, `${A} .panel.signal`, "border-top-color")).toBe(await token(page, "--signal"));
    },
  },
  {
    name: "quoted-steps", text: STEPS, vehicle: TARN, modes: ["team"],
    check: async (page) => {
      await badge("Steps from the document, word for word", "signal")(page);
      await expect(page.locator(`${A} ol.steps li`)).toHaveCount(6);
    },
  },
  {
    name: "fail", text: FRONT, vehicle: LARCH, modes: ["team", "session"],
    check: async (page) => {
      await badge("Unconfirmed, closest passage", "caution")(page);
      expect(await style(page, `${A} .panel.caution`, "border-top-color")).toBe(await token(page, "--caution"));
      await expect(page.getByText("Couldn't confirm a short answer, so here's the passage itself.")).toBeVisible();
      await expect(page.locator(`${A} .hero`)).toHaveCount(0);
    },
  },
  { name: "none", text: UNMATCHED, vehicle: null, modes: ["team"], check: missed({ related: false }) },
  { name: "none-unanswered", text: PLUGS, vehicle: null, modes: ["team", "session"], check: missed({ related: false }) },
  { name: "none-related", text: PLUGS, vehicle: TARN, modes: ["team", "session"], check: missed({ related: true }) },
  {
    // The same question is already on the board: Ask shows that post's progress, never a second send.
    name: "none-identical", text: BEARING, vehicle: TARN, modes: ["team", "session"],
    check: async (page) => {
      const card = page.locator("button.track");
      await expect(card).toContainText("Waiting for an answer");
      await expect(page.getByRole("button", { name: "Send to the shop" })).toHaveCount(0);
      await card.click();
      await expect(page.getByRole("dialog", { name: /./ }).getByText("Sent to the shop")).toBeVisible();
      await page.getByRole("button", { name: "Done" }).click();
    },
  },
  {
    name: "error", text: PLUGS, vehicle: LARCH, modes: ["team", "session"],
    check: async (page) => {
      await expect(page.locator(`${A} .badge.danger`)).toHaveText("Couldn't reach the answer service");
      expect(await style(page, `${A} .badge.danger`, "color")).toBe(await token(page, "--danger"));
      await expect(page.getByRole("button", { name: "Ask again" })).toBeVisible();
      await expect(page.getByRole("button", { name: "Dismiss" })).toBeVisible();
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
        if (s.name !== "none-identical") await expect(latest(page)).toContainText(s.text.replace(/\?$/, ""), { ignoreCase: true });
        await s.check(page);
        if (s.name !== "error") await expectNoRed(page);
        await expectClean(page);
        if (await page.locator(".choice").count()) await expectButtonGeometry(page);
        await shot(page, info, `${mode}-ask-${s.name}`);
      });
    }

    test("network failure is the outage card, and the question is kept", async ({ page }, info) => {
      await open(page, mode);
      await typeMode(page);
      await page.route("**/api/ask", (route) => route.abort("connectionrefused"));
      if (mode === "team") await page.getByRole("textbox", { name: "Question" }).fill(REAR);
      else await page.getByRole("group", { name: "Scripted lines" }).getByRole("button", { name: REAR, exact: true }).click();
      await page.getByRole("button", { name: "Send", exact: true }).click();
      await expect(page.locator(`${A} .badge.danger`)).toHaveText("Couldn't reach the answer service");
      await expect(page.getByText("This isn't a no, it just didn't finish. Your question is kept.")).toBeVisible();
      await expectClean(page);
      await expectButtonGeometry(page);
      await shot(page, info, `${mode}-ask-error-network`);
      await page.unroute("**/api/ask");
      await page.getByRole("button", { name: "Ask again" }).click();
      await expect(page.locator(`${A} .detail`)).toHaveText("Tighten the rear caliper bracket bolts to 58 ft-lb.");
    });

    test("a vehicle tile in the chooser re-asks for that vehicle", async ({ page }) => {
      await open(page, mode);
      await typeMode(page);
      await ask(page, mode, FRONT, null);
      await page.locator(".chooser .st-tile", { hasText: TARN }).click();
      await expect(page.locator(`${A} .hero`)).toHaveText("79 ft-lb");
      await expect(page.locator(`${A} .for`)).toHaveText(`For the ${TARN}`);
    });

    test("the feed keeps each answer, newest expanded, older ones compact", async ({ page }, info) => {
      await open(page, mode);
      await typeMode(page);
      await ask(page, mode, REAR, TARN);
      await ask(page, mode, JACK, TARN);
      await expect(page.locator(`${A} .badge`)).toContainText("Safety rule");
      const older = page.locator(".card", { hasText: REAR });
      await expect(older).toBeVisible();
      await expect(older).toContainText("58");
      await expectClean(page);
      await shot(page, info, `${mode}-ask-feed`);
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

test("a source link opens the document at the cited section", async ({ page }, info) => {
  await open(page, "team");
  await typeMode(page);
  await ask(page, "team", REAR, TARN);
  await page.locator(`${A} .src`).click();
  const doc = page.getByRole("dialog", { name: /./ });
  await expect(doc.getByRole("heading", { name: "Rear brake pad replacement" })).toBeVisible();
  const picked = doc.locator("li.picked");
  await expect(picked).toHaveCount(1);
  await expect(picked).toContainText("Tighten the rear caliper bracket bolts to 58 ft-lb.");
  await expect(picked).toBeInViewport();
  await expectClean(page);
  await shot(page, info, "team-docs-passage-cited");
});
