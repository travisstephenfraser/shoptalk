// The detectors first (planted defects must be caught, so a clean result means something), then
// the measurements no single state covers: the last filter chip reachable by real input, and
// keyboard navigation with a visible focus ring.

import { expect, test, type Page } from "@playwright/test";
import {
  actionButtons, edgeAccents, expectButtonGeometry, expectClean, open, overflow, shot, signIn, token,
} from "./helpers";

async function plant(page: Page, css: string) {
  await page.addStyleTag({ content: css });
}

test.describe("detectors catch planted defects", () => {
  // The page's CSP (default-src 'self') blocks injected styles; the plant needs it bypassed.
  test.use({ bypassCSP: true });
  test("one-sided coloured border on a card", async ({ page }) => {
    await open(page, "team");
    await signIn(page, "4417");
    expect(await edgeAccents(page)).toEqual([]);
    await plant(page, ".st-card { border-left: 4px solid var(--signal) !important; }");
    const found = await edgeAccents(page);
    expect(found.some((f) => /^button\.st-card[^:]*: one-sided left 4px/.test(f)), found.join("\n")).toBe(true);
  });

  test("a long unbroken token in a board tip wraps; with the wrap removed, overflow sees it", async ({ page }, info) => {
    const long = `PN${"7Z34471BRKPADSLIDEPIN".repeat(4)}`;
    await open(page, "team");
    await signIn(page, "4417");
    await page.getByRole("button", { name: "Record a tip" }).click();
    await page.getByRole("textbox", { name: "Tip" }).fill(`Order kit ${long} (${info.project.name} ${Date.now()}).`);
    await page.getByRole("button", { name: "Save tip" }).click();
    await page.getByRole("button", { name: "View tip" }).click();
    await expect(page.locator(".thread h2.qd")).toContainText(long);
    await expect(page.locator(".st-answer .text")).toContainText(long);
    expect(await overflow(page), "horizontal overflow").toEqual([]);
    await plant(page, ".st-user-text { overflow-wrap: normal !important; }");
    expect((await overflow(page)).length, "the unwrapped token is seen").toBeGreaterThan(0);
  });

  test("inset shadow and a thin ::before bar", async ({ page }) => {
    await open(page, "team");
    await signIn(page, "4417");
    await plant(page, ".st-card { box-shadow: inset 3px 0 0 var(--caution) !important; } .st-card::before { content: ''; display: block; width: 3px; height: 30px; background: var(--signal); }");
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

  test("unequal or short paired buttons", async ({ page }) => {
    await open(page, "team");
    await page.getByRole("tab", { name: "Docs" }).click();
    await page.locator(".st-tile").filter({ hasText: "Brakes" }).click();
    await page.getByRole("button", { name: /Front brake pad replacement/ }).first().click();
    await expect(page.getByRole("heading", { name: "Front brake pad replacement" })).toBeVisible();
    await expectButtonGeometry(page);
    await plant(page, ".st-actions { grid-template-columns: 2fr 1fr !important; } .st-btn { height: 40px !important; }");
    const groups = await actionButtons(page);
    const pair = groups.find((g) => g.buttons.length === 2)!;
    expect(Math.abs(pair.buttons[0].width - pair.buttons[1].width)).toBeGreaterThan(0.5);
    expect(pair.buttons[0].height).toBe(40);
  });
});

test.describe("the last filter chip is reachable by real input", () => {
  // The plant of a too-narrow row needs the page's CSP bypassed.
  test.use({ bypassCSP: true });
  /** Where a viewport shows every chip, a controlled overflowing row stands in, so the scroll
   * tests run at every size instead of skipping. `planted` says which one was measured. */
  async function feed(page: Page) {
    await open(page, "team");
    await signIn(page, "4417");
    const row = page.getByRole("group", { name: "Filters" });
    const chips = row.getByRole("button");
    const last = chips.last();
    const overflows = () => row.evaluate((e) => e.scrollWidth > e.clientWidth);
    let planted = false;
    if (!(await overflows())) {
      await plant(page, ".st-chips { width: 200px; }");
      planted = true;
    }
    const scrolls = await overflows();
    return { row, chips, last, scrolls, planted };
  }

  // Fully inside the row's visible box and clear of the fade at its right edge.
  async function inView(page: Page, last: ReturnType<Page["locator"]>) {
    return last.evaluate((chip) => {
      const row = chip.parentElement!;
      const r = chip.getBoundingClientRect();
      const box = row.getBoundingClientRect();
      const fade = parseFloat(getComputedStyle(row, "::after").width) || 0;
      return r.left >= box.left - 0.5 && r.right <= box.right - fade + 0.5 && r.right <= document.documentElement.clientWidth;
    });
  }

  test("wheel (trackpad sideways)", async ({ page }, info) => {
    const { row, last, scrolls } = await feed(page);
    expect(scrolls, "the chip row overflows (real or planted), so reaching the end is a real test").toBe(true);
    expect(await inView(page, last)).toBe(false);
    const box = (await row.boundingBox())!;
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    for (let i = 0; i < 10 && !(await inView(page, last)); i++) await page.mouse.wheel(200, 0);
    expect(await inView(page, last)).toBe(true);
    await last.click();
    await expect(last).toHaveAttribute("aria-pressed", "true");
    await shot(page, info, "team-board-chips-end");
  });

  test("touch swipe", async ({ page }) => {
    const { row, last, scrolls } = await feed(page);
    expect(scrolls, "the chip row overflows (real or planted), so reaching the end is a real test").toBe(true);
    expect(await inView(page, last)).toBe(false);
    const box = (await row.boundingBox())!;
    const cdp = await page.context().newCDPSession(page);
    for (let i = 0; i < 6 && !(await inView(page, last)); i++) {
      await cdp.send("Input.synthesizeScrollGesture", {
        x: Math.round(box.x + box.width - 40),
        y: Math.round(box.y + box.height / 2),
        xDistance: -250,
        yDistance: 0,
        gestureSourceType: "touch",
        speed: 1200,
      });
    }
    expect(await inView(page, last)).toBe(true);
  });

  test("keyboard: Tab reaches it and the browser scrolls it into view", async ({ page }) => {
    const { chips, last, scrolls } = await feed(page);
    expect(scrolls, "the chip row overflows (real or planted)").toBe(true);
    expect(await inView(page, last)).toBe(false);
    const n = await chips.count();
    await chips.first().focus();
    for (let i = 1; i < n; i++) await page.keyboard.press("Tab");
    await expect(last).toBeFocused();
    expect(await inView(page, last)).toBe(true);
    await page.keyboard.press("Enter");
    await expect(last).toHaveAttribute("aria-pressed", "true");
  });
});

test("every chip row on Docs and Ask: the last chip clears the fade when reached", async ({ page }) => {
  await open(page, "team");
  await page.getByRole("group", { name: "Input" }).getByRole("button", { name: "Type" }).click();
  await page.getByRole("textbox", { name: "Question" }).fill("b");
  const rows = [page.getByRole("group", { name: "Part names" })];
  for (const row of rows) await checkRow(page, row);
  await page.getByRole("tab", { name: "Docs" }).click();
  await checkRow(page, page.locator(".home").getByRole("group", { name: "Vehicle" }));
});

async function checkRow(page: Page, row: ReturnType<Page["locator"]>) {
  const last = row.getByRole("button").last();
  await last.focus();
  const clear = await last.evaluate((chip) => {
    const box = chip.parentElement!.getBoundingClientRect();
    const r = chip.getBoundingClientRect();
    const after = getComputedStyle(chip.parentElement!, "::after");
    const fade = after.display === "none" || after.content === "none" ? 0 : parseFloat(after.width) || 0;
    return { ok: r.right <= box.right - fade + 0.5 && r.left >= box.left - 0.5, r: [r.left, r.right], box: [box.left, box.right], fade };
  });
  expect(clear.ok, JSON.stringify(clear)).toBe(true);
}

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
    // To the Docs tab by keyboard.
    await page.getByRole("tab", { name: "Ask" }).focus();
    await page.keyboard.press("Tab");
    await page.keyboard.press("Tab");
    await expect(page.getByRole("tab", { name: "Docs" })).toBeFocused();
    await page.keyboard.press("Enter");
    await expect(page.getByRole("tab", { name: "Docs" })).toHaveAttribute("aria-selected", "true");
    await expect(page.getByRole("searchbox", { name: "Search the documents" })).toBeVisible();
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
    await page.getByRole("group", { name: "Input" }).getByRole("button", { name: "Type" }).focus();
    await page.keyboard.press("Enter");
    await page.getByRole("textbox", { name: "Question" }).focus();
    await page.keyboard.type("what's the torque on the rear caliper bracket bolts");
    await page.keyboard.press("Enter");
    await expect(page.locator(".st-hero-line")).toHaveText("Tighten the rear caliper bracket bolts to 58 ft-lb.");
  });

  test("hold-to-ask by keyboard: Space held records, release sends", async ({ page }) => {
    await open(page, "team");
    await page.locator(".st-ptt").focus();
    await page.keyboard.down(" ");
    await expect(page.locator(".st-ptt")).toContainText("Release to ask");
    await page.waitForTimeout(700);
    await page.keyboard.up(" ");
    await expect(page.locator(".st-hero-line")).toHaveText("Tighten the rear caliper bracket bolts to 58 ft-lb.");
  });
});

test("every first screen is clean at this size", async ({ page }) => {
  await open(page, "team");
  await expectClean(page);
  await page.getByRole("tab", { name: /^Board/ }).click();
  await expectClean(page);
  await page.getByRole("tab", { name: "Docs" }).click();
  await expectClean(page);
});
