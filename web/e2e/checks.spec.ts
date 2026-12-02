// The detectors first (planted defects must be caught, so a clean result means something), then
// the measurements no single state covers: the last filter chip reachable by real input, people's
// own long words wrapping on every screen they reach, and keyboard navigation with a visible focus
// ring.

import { expect, test, type Page } from "@playwright/test";
import {
  actionButtons, ask, edgeAccents, settled, expectButtonGeometry, expectClean, open, overflow, shot, signIn, switchTo, tab, toast,
  token, typeMode,
} from "./helpers";

async function plant(page: Page, css: string) {
  await page.addStyleTag({ content: css });
}

test.describe("detectors catch planted defects", () => {
  // The page's CSP (default-src 'self') blocks injected styles; the plant needs it bypassed.
  test.use({ bypassCSP: true });

  test("one-sided coloured border on a card", async ({ page }) => {
    await open(page, "team");
    await tab(page, "Answer").click();
    await expect(page.locator(".ask-card").first()).toBeVisible();
    expect(await edgeAccents(page)).toEqual([]);
    await plant(page, ".ask-card { border-left: 4px solid var(--signal) !important; }");
    const found = await edgeAccents(page);
    expect(found.some((f) => /^div\.ask-card[^:]*: one-sided left 4px/.test(f)), found.join("\n")).toBe(true);
  });

  test("a long unbroken token in a question wraps on every screen; with the wrap removed, overflow sees it", async ({ page }, info) => {
    const long = `PN${"7Z34471BRKPADSLIDEPIN".repeat(4)}`;
    await open(page, "team");
    await signIn(page, "4417");
    await typeMode(page);
    await ask(page, "team", `Which kit is ${long} for (${info.project.name} ${Date.now()})`);
    await expect(page.locator(".qbig")).toContainText(long);
    expect(await overflow(page), "miss card").toEqual([]);
    await page.getByRole("button", { name: "Send to the shop" }).click();
    await expect(page.locator("button.track")).toContainText(long);
    expect(await overflow(page), "track card").toEqual([]);
    await page.locator("button.track").click();
    await expect(page.getByRole("dialog").locator(".stitle")).toContainText(long);
    expect(await overflow(page), "tracker").toEqual([]);
    await page.locator(".sheet .back").click();

    // A coworker sees it in Answer, and in the composer.
    await switchTo(page, "3301");
    await tab(page, "Answer").click();
    const card = page.locator(".ask-card", { hasText: long });
    await expect(card).toBeVisible();
    expect(await overflow(page), "answer tab").toEqual([]);
    await card.getByRole("button", { name: "Answer" }).click();
    expect(await overflow(page), "composer").toEqual([]);
    await plant(page, ".st-user-text { overflow-wrap: normal !important; }");
    expect((await overflow(page)).length, "the unwrapped token is seen").toBeGreaterThan(0);
    await shot(page, info, "team-long-token-unwrapped");

    // Take the question back off the board, so the seeded board stays as it was.
    await page.locator(".sheet .back").click();
    await switchTo(page, "4417");
    await page.getByRole("button", { name: "Jordan R., your activity" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Undo: You asked the shop" }).first().click();
    await expect(page.getByRole("dialog").getByText("Undone").first()).toBeVisible();
  });

  test("inset shadow and a thin ::before bar", async ({ page }) => {
    await open(page, "team");
    await tab(page, "Answer").click();
    await expect(page.locator(".ask-card").first()).toBeVisible();
    await plant(page, ".ask-card { box-shadow: inset 3px 0 0 var(--caution) !important; } .ask-card::before { content: ''; display: block; width: 3px; height: 30px; background: var(--signal); }");
    const found = await edgeAccents(page);
    expect(found.some((f) => f.includes("inset shadow"))).toBe(true);
    expect(found.some((f) => f.includes("::before: edge bar"))).toBe(true);
  });

  test("horizontal overflow", async ({ page }) => {
    await open(page, "team");
    expect(await overflow(page)).toEqual([]);
    await plant(page, ".head { width: 2000px; }");
    expect((await overflow(page)).length).toBeGreaterThan(0);
  });

  test("short action buttons", async ({ page }) => {
    await open(page, "team");
    await typeMode(page);
    await ask(page, "team", "weather zeppelin radar");
    await expectButtonGeometry(page);
    await plant(page, ".choice .btn { min-height: 0 !important; height: 40px !important; }");
    const groups = await actionButtons(page);
    const row = groups.find((g) => g.buttons.some((b) => b.text === "Send to the shop"))!;
    expect(row.buttons.map((b) => b.height)).toEqual([40, 40]);
  });
});

test.describe("the last vehicle chip in Docs is reachable by real input", () => {
  // The plant of a too-narrow row needs the page's CSP bypassed.
  test.use({ bypassCSP: true });
  /** Where a viewport shows every chip, a narrowed row stands in, so the scroll tests run at every
   * size instead of skipping. */
  async function row(page: Page) {
    await open(page, "team");
    await page.getByRole("button", { name: "Docs", exact: true }).click();
    await settled(page);
    const group = page.getByRole("dialog").getByRole("group", { name: "Vehicle" });
    const chips = group.getByRole("button");
    const last = chips.last();
    const overflows = () => group.evaluate((e) => e.scrollWidth > e.clientWidth);
    if (!(await overflows())) await plant(page, '.sheet [aria-label="Vehicle"] { width: 120px !important; }');
    return { group, chips, last, scrolls: await overflows() };
  }

  // Fully inside the row's visible box.
  async function inView(last: ReturnType<Page["locator"]>) {
    return last.evaluate((chip) => {
      const box = chip.parentElement!.getBoundingClientRect();
      const r = chip.getBoundingClientRect();
      return r.left >= box.left - 0.5 && r.right <= box.right + 0.5 && r.right <= document.documentElement.clientWidth;
    });
  }

  test("wheel (trackpad sideways)", async ({ page }, info) => {
    const { group, last, scrolls } = await row(page);
    expect(scrolls, "the chip row overflows (real or planted), so reaching the end is a real test").toBe(true);
    expect(await inView(last)).toBe(false);
    const box = (await group.boundingBox())!;
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    for (let i = 0; i < 10 && !(await inView(last)); i++) await page.mouse.wheel(200, 0);
    expect(await inView(last)).toBe(true);
    await last.click();
    await expect(last).toHaveAttribute("aria-pressed", "true");
    await shot(page, info, "team-docs-chips-end");
  });

  test("touch swipe", async ({ page }) => {
    const { group, last, scrolls } = await row(page);
    expect(scrolls).toBe(true);
    expect(await inView(last)).toBe(false);
    const box = (await group.boundingBox())!;
    const cdp = await page.context().newCDPSession(page);
    for (let i = 0; i < 6 && !(await inView(last)); i++) {
      await cdp.send("Input.synthesizeScrollGesture", {
        x: Math.round(box.x + box.width - 10),
        y: Math.round(box.y + box.height / 2),
        xDistance: -250,
        yDistance: 0,
        gestureSourceType: "touch",
        speed: 1200,
      });
    }
    expect(await inView(last)).toBe(true);
  });

  test("keyboard: Tab reaches it and the browser scrolls it into view", async ({ page }) => {
    const { chips, last, scrolls } = await row(page);
    expect(scrolls).toBe(true);
    expect(await inView(last)).toBe(false);
    const n = await chips.count();
    await chips.first().focus();
    for (let i = 1; i < n; i++) await page.keyboard.press("Tab");
    await expect(last).toBeFocused();
    const where = await last.evaluate((c) => ({ c: [c.getBoundingClientRect().left, c.getBoundingClientRect().right], row: [c.parentElement!.getBoundingClientRect().left, c.parentElement!.getBoundingClientRect().right], sl: c.parentElement!.scrollLeft, sw: c.parentElement!.scrollWidth }));
    expect(await inView(last), JSON.stringify(where)).toBe(true);
    await page.keyboard.press("Enter");
    await expect(last).toHaveAttribute("aria-pressed", "true");
  });
});

test("Ask's part-name chips: the last one is inside the row when reached", async ({ page }) => {
  await open(page, "team");
  await typeMode(page);
  await page.getByRole("textbox", { name: "Question" }).fill("b");
  const last = page.getByRole("group", { name: "Part names" }).getByRole("button").last();
  await last.focus();
  const clear = await last.evaluate((chip) => {
    const box = chip.parentElement!.getBoundingClientRect();
    const r = chip.getBoundingClientRect();
    return { ok: r.right <= box.right + 0.5 && r.left >= box.left - 0.5, r: [r.left, r.right], box: [box.left, box.right] };
  });
  expect(clear.ok, JSON.stringify(clear)).toBe(true);
});

test.describe("keyboard", () => {
  async function ring(page: Page) {
    return page.evaluate(() => {
      const el = document.activeElement as HTMLElement;
      const s = getComputedStyle(el);
      return { tag: el.tagName, text: (el.getAttribute("aria-label") ?? el.textContent ?? "").trim().slice(0, 30), style: s.outlineStyle, width: s.outlineWidth, color: s.outlineColor };
    });
  }

  test("every stop on Ask has the focus ring, and the tabs work from the keyboard", async ({ page }) => {
    await open(page, "team");
    const focus = await token(page, "--focus");
    const seen: string[] = [];
    for (let i = 0; i < 12; i++) {
      await page.keyboard.press("Tab");
      const r = await ring(page);
      if (r.tag === "BODY") break;
      seen.push(`${r.tag} ${r.text}`);
      expect(r.style, `${r.tag} "${r.text}" outline`).toBe("solid");
      expect(r.width, `${r.tag} "${r.text}" outline width`).toBe("2px");
      expect(r.color, `${r.tag} "${r.text}" outline colour`).toBe(focus);
    }
    expect(seen.length).toBeGreaterThan(4);
    // To the Answer tab by keyboard.
    await tab(page, "Ask").focus();
    await page.keyboard.press("Tab");
    await expect(tab(page, "Answer")).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(tab(page, "Answer")).toHaveAttribute("aria-current", "page");
    await expect(page.getByRole("heading", { name: "Help your shop" })).toBeVisible();
  });

  test("a sheet takes focus, Escape closes it and nothing behind it is reachable meanwhile", async ({ page }) => {
    await open(page, "team");
    const docs = page.getByRole("button", { name: "Docs", exact: true });
    await docs.focus();
    await page.keyboard.press("Enter");
    const sheet = page.getByRole("dialog", { name: "Docs" });
    await expect(sheet).toBeVisible();
    for (let i = 0; i < 8; i++) {
      await page.keyboard.press("Tab");
      const inside = await page.evaluate(() => {
        const a = document.activeElement;
        return !a || a === document.body || !!a.closest(".sheet");
      });
      expect(inside, "focus stays out of the inert screen").toBe(true);
    }
    await page.keyboard.press("Escape");
    await expect(sheet).toHaveCount(0);
  });

  test("debug drawer by keyboard: the wordmark opens it, Tab stays inside, Escape returns focus", async ({ page }) => {
    await open(page, "team");
    const mark = page.getByRole("button", { name: "ShopTalk" });
    await mark.focus();
    await page.keyboard.press("Enter");
    const drawer = page.getByRole("dialog", { name: "Debug" });
    await expect(drawer).toBeVisible();
    for (const key of ["Tab", "Tab", "Tab", "Shift+Tab", "Shift+Tab", "Shift+Tab"]) {
      await page.keyboard.press(key);
      expect(await drawer.evaluate((d) => d.contains(document.activeElement)), `${key} stays in the drawer`).toBe(true);
    }
    await page.keyboard.press("Escape");
    await expect(drawer).toHaveCount(0);
    await expect(mark).toBeFocused();
    await page.keyboard.press(" ");
    await expect(drawer).toBeVisible();
    await page.getByRole("button", { name: "Close" }).click();
    await expect(mark).toBeFocused();
  });

  test("ask by keyboard alone: type, send, and read the answer", async ({ page }) => {
    await open(page, "team");
    await page.getByRole("button", { name: "Type instead" }).focus();
    await page.keyboard.press("Enter");
    await page.getByRole("textbox", { name: "Question" }).focus();
    await page.keyboard.type("what's the torque on the rear caliper bracket bolts");
    await page.keyboard.press("Enter");
    await expect(page.locator('section[aria-label="Answer"] .detail')).toHaveText("Tighten the rear caliper bracket bolts to 58 ft-lb.");
  });

  test("hold-to-ask by keyboard: Space held records, release sends", async ({ page }) => {
    await open(page, "team");
    await page.locator(".st-ptt").focus();
    await page.keyboard.down(" ");
    await expect(page.locator(".st-ptt")).toContainText("Release to ask");
    await page.waitForTimeout(700);
    await page.keyboard.up(" ");
    await expect(page.locator('section[aria-label="Answer"] .detail')).toHaveText("Tighten the rear caliper bracket bolts to 58 ft-lb.");
  });
});

test("every first screen is clean at this size", async ({ page }, info) => {
  await open(page, "team");
  await expectClean(page);
  await shot(page, info, "team-ask-empty");
  await tab(page, "Answer").click();
  await expectClean(page);
  await shot(page, info, "team-answer-tab");
  await page.getByRole("button", { name: "Docs", exact: true }).click();
  await expectClean(page);
  await page.locator(".sheet .back").click();
  await signIn(page, "5120");
  await tab(page, "Approve").click();
  await expect(page.locator(".scard.top")).toBeVisible();
  await expectClean(page);
  await page.getByRole("button", { name: "Dana M., your activity" }).click();
  await expectClean(page);
  await shot(page, info, "team-activity");
  await expect(toast(page)).toHaveCount(0);
});
