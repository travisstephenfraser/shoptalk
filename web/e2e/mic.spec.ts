// The microphone lifecycle on Chrome's fake device (a generated tone, no person, no real mic): the
// real AudioRecorder and worklet record, the WAV goes to /api/transcribe (the fake Whisper hears a
// fixed catalog line), the answer shows, and every track the page opened is stopped afterwards.

import { expect, test, type Page } from "@playwright/test";
import { REAR, expectClean, latest, open, shot, signIn, tab, type Mode } from "./helpers";

const ANSWER = 'section[aria-label="Answer"] .detail';

// Records every stream the page opens, so the spec can see that each one is released.
async function watchStreams(page: Page) {
  await page.addInitScript(() => {
    const w = window as unknown as { __streams: MediaStream[] };
    w.__streams = [];
    const original = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    navigator.mediaDevices.getUserMedia = async (c) => {
      const s = await original(c);
      w.__streams.push(s);
      return s;
    };
  });
}
const tracks = (page: Page) =>
  page.evaluate(() =>
    (window as unknown as { __streams: MediaStream[] }).__streams.flatMap((s) => s.getTracks().map((t) => t.readyState)),
  );

for (const mode of ["team", "session"] as Mode[]) {
  test.describe(`${mode} mode microphone`, () => {
    test.beforeEach(async ({ page }) => watchStreams(page));

    test("hold, speak, release: transcribed, answered, mic released", async ({ page }, info) => {
      await open(page, mode);
      const ptt = page.locator(".st-ptt");
      await expect(ptt).toContainText("Hold to ask");
      const box = (await ptt.boundingBox())!;
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
      await page.mouse.down();
      await expect(ptt).toContainText("Release to ask");
      await expect(page.locator(".st-meter")).toBeVisible();
      expect(await tracks(page)).toEqual(["live"]);
      await expectClean(page);
      await shot(page, info, `${mode}-ask-recording`);
      await page.waitForTimeout(900);
      await page.mouse.up();
      await expect(latest(page)).toContainText(REAR);
      await expect(page.locator(ANSWER)).toHaveText("Tighten the rear caliper bracket bolts to 58 ft-lb.");
      await expect.poll(() => tracks(page)).toEqual(["ended"]);
    });

    test("tap to start, tap to stop", async ({ page }) => {
      await open(page, mode);
      const ptt = page.locator(".st-ptt");
      await ptt.click();
      await expect(ptt).toContainText("Tap to send");
      await page.waitForTimeout(800);
      await ptt.click();
      await expect(page.locator(ANSWER)).toHaveText("Tighten the rear caliper bracket bolts to 58 ft-lb.");
      await expect.poll(() => tracks(page)).toEqual(["ended"]);
    });

    test("cancel while recording discards it and releases the mic", async ({ page }) => {
      await open(page, mode);
      const ptt = page.locator(".st-ptt");
      await ptt.click();
      await expect(ptt).toContainText("Tap to send");
      let transcribed = false;
      page.on("request", (r) => {
        if (r.url().endsWith("/api/transcribe")) transcribed = true;
      });
      await page.getByRole("button", { name: "Cancel" }).click();
      await expect(ptt).toContainText("Hold to ask");
      await expect.poll(() => tracks(page)).toEqual(["ended"]);
      expect(transcribed).toBe(false);
    });

    test("leaving for another tab abandons a recording", async ({ page }) => {
      await open(page, mode);
      const ptt = page.locator(".st-ptt");
      await ptt.click();
      await expect(ptt).toContainText("Tap to send");
      await tab(page, "Answer").click();
      await expect.poll(() => tracks(page)).toEqual(["ended"]);
      await tab(page, "Ask").click();
      await expect(ptt).toContainText("Hold to ask");
    });

    test("the board composer's mic writes the transcript into the answer box only", async ({ page }) => {
      await open(page, mode);
      await signIn(page, "4417");
      await tab(page, "Answer").click();
      await page.locator(".ask-card").first().getByRole("button", { name: "Answer" }).click();
      const mic = page.getByRole("button", { name: "Hold to say your answer" });
      const box = (await mic.boundingBox())!;
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
      let asked = false;
      page.on("request", (r) => {
        if (r.url().endsWith("/api/ask")) asked = true;
      });
      await page.mouse.down();
      await page.waitForTimeout(900);
      await page.mouse.up();
      if (mode === "team") {
        await expect(page.getByRole("textbox", { name: "Your answer" })).toHaveValue(REAR);
      } else {
        // The heard line is a catalog question, not a scripted reply: refused on the device.
        await expect(page.getByText("That wasn't one of the scripted lines.").first()).toBeVisible();
      }
      await expect.poll(() => tracks(page)).toEqual(["ended"]);
      expect(asked).toBe(false);
    });
  });
}
