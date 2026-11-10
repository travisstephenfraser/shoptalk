// Shared steps and measurements for the browser acceptance. Every measurement here reads the live
// page's computed styles and layout; each detector has a planted-defect spec (checks.spec.ts) that
// proves it fires, so a check that silently reads nothing cannot pass as a clean result.

import { expect, test, type Page, type TestInfo } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { dirname, join } from "node:path";

export type Mode = "team" | "session";
/** One testing app per viewport and mode (playwright.config.ts webServer). */
const PORTS: Record<string, Record<Mode, number>> = {
  "390x844": { team: 5058, session: 5059 },
  "360x740": { team: 5062, session: 5063 }, // not 5060/5061: Chrome blocks the SIP ports
  "1180x820": { team: 5064, session: 5065 }, // tablet
};
export const base = (mode: Mode) => `http://127.0.0.1:${PORTS[test.info().project.name][mode]}`;

// The scripted lines (app/testing_app.py LINES; states asserted in tests/test_testing_app.py).
export const REAR = "what's the torque on the rear caliper bracket bolts";
export const FRONT = "how tight do the front caliper bracket bolts go";
export const JACK = "can i work under the car on just the jack";
export const STEPS = "walk me through the rear brake pad replacement"; // team mode only
export const LUGS = "what is the lug nut torque";
export const BEARING = "What's the torque on the rear wheel bearing nut?";
export const PLUGS = "what's the torque for the spark plugs";
export const UNMATCHED = "weather zeppelin radar"; // team mode only
export const TARN = "Tarn sedan";
/** The seeded lead-approved answer, also the seeded note on front-brake-pads. */
export const APPROVED = "Only when the fluid is dark or past two years. Check the date tag on the cap.";
export const LARCH = "Larch pickup";

/** Where Travis finds the screenshots: web/test-results/screens/<viewport>/<name>.png. */
export async function shot(page: Page, info: TestInfo, name: string) {
  const path = join(info.config.rootDir, "..", "test-results", "screens", info.project.name, `${name}.png`);
  mkdirSync(dirname(path), { recursive: true });
  await page.screenshot({ path, fullPage: true });
}

export async function open(page: Page, mode: Mode) {
  await page.goto(base(mode) + "/");
  await expect(page.getByText(mode === "team" ? "Team mode" : "Pilot session · scripted")).toBeVisible();
}

export async function typeMode(page: Page) {
  await page.getByRole("group", { name: "Input" }).getByRole("button", { name: "Type" }).click();
  await expect(page.getByRole("textbox", { name: "Question" })).toBeVisible();
}

export async function setVehicle(page: Page, vehicle: string | null) {
  await page.getByRole("button", { name: /^Vehicle:/ }).click();
  await page.getByRole("option", { name: vehicle ?? "Any vehicle" }).click();
  await expect(page.getByRole("button", { name: `Vehicle: ${vehicle ?? "Any vehicle"}` })).toBeVisible();
}

/** Types (team) or chooses (session) the line and sends it; waits for the answer. */
export async function ask(page: Page, mode: Mode, text: string, vehicle: string | null = null) {
  await setVehicle(page, vehicle);
  if (mode === "team") {
    await page.getByRole("textbox", { name: "Question" }).fill(text);
  } else {
    await page.getByRole("group", { name: "Scripted lines" }).getByRole("button", { name: text, exact: true }).click();
  }
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await expect(page.getByRole("region", { name: "Answer" })).toBeVisible();
}

export async function signIn(page: Page, id: string) {
  await page.getByRole("tab", { name: /^Board/ }).click();
  await page.getByRole("group", { name: "People on the roster" }).getByRole("button", { name: new RegExp(`ID ${id}`) }).click();
  await page.getByRole("button", { name: "Look up" }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByRole("region", { name: "Board" })).toBeVisible();
}

// --- measurements ---------------------------------------------------------------------------

/** A token's value as the browser computes it (rgb(...)), read from the live stylesheet. */
export async function token(page: Page, name: string): Promise<string> {
  return page.evaluate((n) => {
    const probe = document.createElement("i");
    probe.style.color = `var(${n})`;
    document.body.append(probe);
    const c = getComputedStyle(probe).color;
    probe.remove();
    return c;
  }, name);
}

export async function style(page: Page, selector: string, prop: string): Promise<string> {
  return page.locator(selector).first().evaluate((el, p) => getComputedStyle(el).getPropertyValue(p), prop);
}

/** Elements whose box pokes out past the viewport's right edge without a clipping ancestor, plus
 * the document's own horizontal scroll. Empty means no horizontal layout overflow. */
export async function overflow(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const width = document.documentElement.clientWidth;
    const out: string[] = [];
    const scroller = document.scrollingElement!;
    if (scroller.scrollWidth > scroller.clientWidth) out.push(`document scrollWidth ${scroller.scrollWidth} > ${scroller.clientWidth}`);
    const clipped = (el: Element) => {
      for (let p = el.parentElement; p; p = p.parentElement) {
        const ox = getComputedStyle(p).overflowX;
        if (ox !== "visible") return p !== document.body && p !== document.documentElement;
      }
      return false;
    };
    for (const el of document.querySelectorAll("body *")) {
      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) continue;
      if ((r.right > width + 0.5 || r.left < -0.5) && !clipped(el)) {
        out.push(`${el.tagName.toLowerCase()}.${[...el.classList].join(".")} [${Math.round(r.left)}, ${Math.round(r.right)}] "${(el.textContent ?? "").trim().slice(0, 40)}"`);
      }
    }
    return out;
  });
}

/** Edge accents: a border side that differs from the others in a colour that is not a plain
 * divider line, any inset shadow, and thin coloured bars drawn by ::before/::after. */
export async function edgeAccents(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const rgb = (n: string) => {
      const i = document.createElement("i");
      i.style.color = `var(${n})`;
      document.body.append(i);
      const c = getComputedStyle(i).color;
      i.remove();
      return c;
    };
    const dividers = new Set([rgb("--line"), rgb("--line-strong")]);
    const out: string[] = [];
    const name = (el: Element) => `${el.tagName.toLowerCase()}.${[...el.classList].join(".")}`;
    for (const el of document.querySelectorAll("body *")) {
      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) continue;
      const s = getComputedStyle(el);
      const sides = ["top", "right", "bottom", "left"].map((side) => ({
        side,
        width: parseFloat(s.getPropertyValue(`border-${side}-width`)),
        color: s.getPropertyValue(`border-${side}-color`),
        style: s.getPropertyValue(`border-${side}-style`),
      }));
      const drawn = sides.filter((x) => x.width > 0 && x.style !== "none" && x.style !== "hidden");
      const uniform =
        drawn.length === 0 ||
        (drawn.length === 4 && drawn.every((x) => x.width === drawn[0].width && x.color === drawn[0].color));
      if (!uniform) {
        const accents = drawn.filter((x) => !dividers.has(x.color));
        if (accents.length) out.push(`${name(el)}: one-sided ${accents.map((a) => `${a.side} ${a.width}px ${a.color}`).join(", ")}`);
        if (drawn.length && drawn.some((x) => x.width > 1)) out.push(`${name(el)}: uneven border ${drawn.map((d) => `${d.side} ${d.width}px`).join(", ")}`);
      }
      if (/inset/.test(s.boxShadow)) out.push(`${name(el)}: inset shadow ${s.boxShadow}`);
      for (const pseudo of ["::before", "::after"]) {
        const p = getComputedStyle(el, pseudo);
        if (p.content === "none" || p.content === "normal") continue;
        const w = parseFloat(p.width);
        const h = parseFloat(p.height);
        const painted = p.backgroundColor !== "rgba(0, 0, 0, 0)" || p.backgroundImage !== "none";
        if (painted && ((w > 0 && w <= 6 && h > 12) || (h > 0 && h <= 6 && w > 12))) out.push(`${name(el)}${pseudo}: edge bar ${w}x${h}`);
        const pb = ["top", "right", "bottom", "left"].filter((side) => parseFloat(p.getPropertyValue(`border-${side}-width`)) > 0);
        if (pb.length > 0 && pb.length < 4) out.push(`${name(el)}${pseudo}: one-sided border ${pb.join(",")}`);
      }
    }
    return out;
  });
}

/** Paired buttons (an .st-actions grid with two) and single action buttons: outer size. */
export async function actionButtons(page: Page) {
  return page.evaluate(() =>
    [...document.querySelectorAll(".st-actions")]
      .filter((g) => g.getBoundingClientRect().height > 0)
      .map((g) => ({
        where: (g.closest("[aria-label]")?.getAttribute("aria-label") ?? "") + " " + (g.textContent ?? "").trim().replace(/\s+/g, " ").slice(0, 50),
        buttons: [...g.querySelectorAll(":scope > button, :scope > .st-btn")].map((b) => {
          const r = b.getBoundingClientRect();
          return { text: (b.textContent ?? "").trim(), width: r.width, height: r.height };
        }),
      })),
  );
}

export async function expectButtonGeometry(page: Page) {
  const groups = await actionButtons(page);
  expect(groups.length, "no action buttons measured").toBeGreaterThan(0);
  for (const g of groups) {
    for (const b of g.buttons) expect(b.height, `${g.where}: "${b.text}" height`).toBe(46);
    if (g.buttons.length === 2) {
      expect(Math.abs(g.buttons[0].width - g.buttons[1].width), `${g.where}: paired widths ${g.buttons.map((b) => b.width)}`).toBeLessThanOrEqual(0.5);
    }
  }
  return groups;
}

/** Every visible tag is the fixed 70px wide and its label fits inside it (no clipped or spilled text). */
export async function expectTags(page: Page) {
  const widths = await page.locator(".st-tag").evaluateAll((els) =>
    els
      .filter((e) => e.getBoundingClientRect().height > 0)
      .map((e) => {
        // The label's own line boxes: more than one means it wrapped inside the fixed tag.
        const range = document.createRange();
        range.selectNodeContents(e);
        const lines = new Set([...range.getClientRects()].map((r) => Math.round(r.top))).size;
        return { text: (e.textContent ?? "").trim(), width: e.getBoundingClientRect().width, sw: e.scrollWidth, cw: e.clientWidth, sh: e.scrollHeight, ch: e.clientHeight, lines };
      }),
  );
  for (const t of widths) {
    expect(t.width, `tag "${t.text}" width`).toBe(70);
    expect(t.sw, `tag "${t.text}" label fits across`).toBeLessThanOrEqual(t.cw);
    expect(t.sh, `tag "${t.text}" label fits down`).toBeLessThanOrEqual(t.ch);
    expect(t.lines, `tag "${t.text}" label on one line`).toBe(1);
  }
  return widths;
}

/** The checks every screen gets: no horizontal overflow, no edge accents. */
export async function expectClean(page: Page) {
  expect(await overflow(page), "horizontal overflow").toEqual([]);
  expect(await edgeAccents(page), "edge accents").toEqual([]);
}

/** Red is for an outage only: no danger colour anywhere on a screen that is not one. */
export async function expectNoRed(page: Page) {
  const found = await page.evaluate(() => {
    const rgb = (n: string) => {
      const i = document.createElement("i");
      i.style.color = `var(${n})`;
      document.body.append(i);
      const c = getComputedStyle(i).color;
      i.remove();
      return c;
    };
    const red = new Set([rgb("--danger"), rgb("--danger-soft")]);
    const out: string[] = [];
    for (const el of document.querySelectorAll("body *")) {
      if (el.getBoundingClientRect().height === 0) continue;
      const s = getComputedStyle(el);
      if (red.has(s.color) && (el.textContent ?? "").trim()) out.push(`${el.tagName}.${el.className} color`);
      if (red.has(s.backgroundColor)) out.push(`${el.tagName}.${el.className} background`);
      for (const side of ["top", "right", "bottom", "left"]) {
        if (parseFloat(s.getPropertyValue(`border-${side}-width`)) > 0 && red.has(s.getPropertyValue(`border-${side}-color`))) out.push(`${el.tagName}.${el.className} border-${side}`);
      }
    }
    return out;
  });
  expect(found, "red outside an outage").toEqual([]);
}
