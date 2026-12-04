// The Ask / Answer / Approve loop in both modes over the seeded board (app/testing_app.py seed):
// sign-in, sending a question the manuals don't cover, a coworker answering it, and a lead
// approving (into Docs), rejecting or setting it aside, each with Undo. Board text is coworkers'
// words: it is never styled as document guidance, and it never reaches Ask's answers.
//
// The board persists across the tests of one run (one server per viewport and mode), so every test
// leaves the seeded posts as it found them, or works on a post of its own.

import { expect, test, type Page } from "@playwright/test";
import {
  BEARING, PLUGS, TARN,
  ask, expectButtonGeometry, expectClean, expectNoRed, latest, open, pickPerson, shot, signIn, switchTo, tab, toast, typeMode,
  type Mode,
} from "./helpers";

const WARNING_LIGHT = "Is it OK to drive the Larch pickup with the brake warning light on?";
const JORDAN = "4417";
const DANA = "5120";
/** The seeded answered post (Priya's), and Jordan's seeded answer on it. */
const SEEDED_ANSWER = "I think it's in the service binder, not our docs.";

const answerCard = (page: Page, question: string) => page.locator(".ask-card", { hasText: question });
const approveCard = (page: Page) => page.locator(".scard.top");

/** Answer `question` from the Answer tab: typed in team mode, a scripted reply in session mode. */
async function answer(page: Page, mode: Mode, question: string, text: string): Promise<string> {
  await tab(page, "Answer").click();
  await answerCard(page, question).getByRole("button", { name: "Answer" }).click();
  const sheet = page.getByRole("dialog", { name: "Answer a question" });
  await expect(sheet.getByRole("heading", { name: question })).toBeVisible();
  if (mode === "team") {
    await sheet.getByRole("textbox", { name: "Your answer" }).fill(text);
  } else {
    const reply = sheet.getByRole("group", { name: "Scripted replies" }).getByRole("button").first();
    text = (await reply.textContent())!.trim();
    await reply.click();
  }
  await sheet.getByRole("button", { name: "Send answer" }).click();
  await expect(sheet).toHaveCount(0);
  return text;
}

for (const mode of ["team", "session"] as Mode[]) {
  test.describe(`${mode} mode loop`, () => {
    test("sign-in lists the fictional roster, and tapping a name signs in", async ({ page }, info) => {
      await open(page, mode);
      await page.getByRole("button", { name: "Sign in", exact: true }).click();
      const people = page.getByRole("group", { name: "People on the roster" }).getByRole("button");
      await expect(people).toHaveCount(4);
      await expect(page.getByText("Roles are simulated for this pilot.")).toBeVisible();
      await expectClean(page);
      await shot(page, info, `${mode}-signin`);
      await pickPerson(page, JORDAN);
      await expect(page.getByRole("button", { name: "Jordan R., your activity" })).toHaveText("JR");
      // A technician answers but never approves.
      await expect(tab(page, "Approve")).toHaveCount(0);
    });

    test("send a question the manuals don't cover, see its progress, and undo it", async ({ page }, info) => {
      await open(page, mode);
      await typeMode(page);
      // Team mode sends a fresh question; session mode sends the scripted spark-plug line.
      const question = mode === "team" ? `Does the Tarn sedan use a crush washer on the cooler line? ${info.project.name} ${Date.now()}` : PLUGS;
      await ask(page, mode, question, null);
      await expectButtonGeometry(page);
      await shot(page, info, `${mode}-ask-miss`);
      await page.getByRole("button", { name: "Send to the shop" }).click();
      // Nobody is signed in yet: who is asking comes first, then the question goes.
      await pickPerson(page, JORDAN);
      await expect(toast(page)).toContainText("Sent to the shop.");
      const track = page.locator("button.track");
      await expect(track).toContainText("Waiting for an answer");
      await expectClean(page);
      await expectNoRed(page);
      await shot(page, info, `${mode}-ask-sent`);

      await track.click();
      const tracker = page.getByRole("dialog");
      await expect(tracker.getByText("Sent to the shop")).toBeVisible();
      await expect(tracker.getByText("Someone answers")).toBeVisible();
      await expectClean(page);
      await shot(page, info, `${mode}-tracker`);
      await tracker.getByRole("button", { name: "Done" }).click();

      // Undo takes it back off the board: the miss card offers Send again.
      await page.getByRole("button", { name: "Jordan R., your activity" }).click();
      const activity = page.getByRole("dialog");
      await expect(activity.getByText("You asked the shop").first()).toBeVisible();
      await expectClean(page);
      await shot(page, info, `${mode}-activity`);
      await activity.getByRole("button", { name: "Undo: You asked the shop" }).first().click();
      await expect(activity.getByText("Undone").first()).toBeVisible();
      await page.locator(".sheet .back").click();
    });

    test("answer a coworker's question, then a lead approves it into Docs, and undoes that", async ({ page }, info) => {
      await open(page, mode);
      await signIn(page, JORDAN);
      await tab(page, "Answer").click();
      await expect(answerCard(page, BEARING)).toBeVisible();
      await expect(answerCard(page, WARNING_LIGHT)).toBeVisible();
      await expectClean(page);
      await expectNoRed(page);
      await shot(page, info, `${mode}-answer-tab`);
      const said = await answer(page, mode, BEARING, `Check the hub nut spec in the service binder (${info.project.name} ${Date.now()}).`);
      await expect(toast(page)).toContainText("Answer sent. Chris P. sees it now.");
      await expect(answerCard(page, BEARING)).toHaveCount(0);

      await switchTo(page, DANA);
      await tab(page, "Approve").click();
      // Oldest question first: Chris's bearing question (seeded first), now with Jordan's answer.
      await expect(tab(page, "Approve")).toHaveText(/Approve\s*2/);
      await expectClean(page);
      await expectNoRed(page);
      await shot(page, info, `${mode}-approve-stack`);
      await expect(approveCard(page)).toContainText(said);
      await page.getByRole("button", { name: "Approve", exact: true }).click();
      // The question names a vehicle but no job: the lead picks the document the note goes in.
      const picker = page.getByRole("dialog");
      await expect(picker.getByRole("heading", { name: "Which doc does it belong in?" })).toBeVisible();
      await expectClean(page);
      await shot(page, info, `${mode}-approve-pick`);
      const target = picker.locator("button.card", { hasText: "Rear brake pad replacement" }).first();
      await target.click();
      await expect(toast(page)).toContainText("Approved. It's in Docs under Rear brake pad replacement.");

      // In Docs: the note on that document, with who said it and who approved it.
      await page.getByRole("button", { name: "Docs", exact: true }).click();
      await page.getByRole("group", { name: "Vehicle" }).getByRole("button", { name: TARN }).click();
      await page.getByRole("dialog").locator("button.card", { hasText: "Rear brake pad replacement" }).first().click();
      const doc = page.getByRole("dialog");
      const note = doc.locator("li", { hasText: said });
      await expect(note).toContainText("From Jordan R., approved by Dana M.");
      await expectClean(page);
      await shot(page, info, `${mode}-doc-note`);

      // Undo from the activity sheet: the approval and its note go; the answer waits again.
      await page.locator(".sheet .back").click(); // to the library
      await page.locator(".sheet .back").click(); // closed
      await page.getByRole("button", { name: "Dana M., your activity" }).click();
      const activity = page.getByRole("dialog");
      await activity.getByRole("button", { name: /^Undo: You added a note to/ }).first().click();
      await activity.getByRole("button", { name: /^Undo: You approved an answer/ }).first().click();
      await page.locator(".sheet .back").click();
      await tab(page, "Approve").click();
      await expect(approveCard(page)).toContainText(said);

      // Leave the board as seeded: reject Jordan's answer, so the question is open again.
      await page.getByRole("button", { name: "Reject", exact: true }).click();
      await expect(toast(page)).toContainText("Rejected. It's open for a better answer.");
      await expect(approveCard(page)).toContainText(SEEDED_ANSWER);
      await tab(page, "Answer").click();
      await expect(answerCard(page, BEARING)).toBeVisible();
    });

    test("Save for later sets an answer aside on this device; Check it now brings it back", async ({ page }, info) => {
      await open(page, mode);
      await signIn(page, DANA);
      await tab(page, "Approve").click();
      await expect(approveCard(page)).toContainText(SEEDED_ANSWER);
      await page.getByRole("button", { name: "Save for later" }).click();
      await expect(toast(page)).toContainText("Saved for later.");
      await expect(page.getByText("Nothing new right now")).toBeVisible();
      await expectClean(page);
      await page.getByRole("button", { name: "1 for later" }).click();
      await expect(page.getByRole("heading", { name: "Saved for later" })).toBeVisible();
      await expectClean(page);
      await shot(page, info, `${mode}-approve-later`);
      await page.getByRole("dialog").getByRole("button", { name: "Check it now" }).click();
      await expect(approveCard(page)).toContainText(SEEDED_ANSWER);
    });

    test("Reject sends an answer back; Undo restores it", async ({ page }) => {
      await open(page, mode);
      await signIn(page, DANA);
      await tab(page, "Approve").click();
      await expect(approveCard(page)).toContainText(SEEDED_ANSWER);
      await page.getByRole("button", { name: "Reject", exact: true }).click();
      await expect(toast(page)).toContainText("Rejected. It's open for a better answer.");
      await expect(page.getByText("All caught up")).toBeVisible();
      await toast(page).getByRole("button", { name: "Undo" }).click();
      await expect(toast(page)).toContainText("Undone.");
      await expect(approveCard(page)).toContainText(SEEDED_ANSWER);
    });
  });
}

test("share a tip; a lead files it where the shop's search suggests, then undoes that (team mode)", async ({ page }, info) => {
  const tip = `Back the rear slide pins out by hand first; they strip if you rush them. (${info.project.name} ${Date.now()})`;
  await open(page, "team");
  await signIn(page, JORDAN);
  await tab(page, "Answer").click();
  await page.getByRole("button", { name: /Share a tip/ }).click();
  const sheet = page.getByRole("dialog", { name: "Share a tip" });
  await expect(sheet.getByRole("button", { name: "Hold to say your tip" })).toBeVisible();
  await sheet.getByRole("textbox", { name: "Your tip" }).fill(tip);
  await sheet.getByRole("group", { name: "Which vehicle is it for?" }).getByRole("button", { name: TARN }).click();
  await expectButtonGeometry(page);
  await expectClean(page);
  await expectNoRed(page);
  await shot(page, info, "team-tip-share");
  await sheet.getByRole("button", { name: "Save tip" }).click();
  await expect(toast(page)).toContainText("Tip saved. A lead checks it before it goes in Docs.");

  await switchTo(page, DANA);
  await tab(page, "Approve").click();
  // The seeded answer is older: set it aside on this device so the tip is on top.
  await expect(approveCard(page)).toContainText(SEEDED_ANSWER);
  await page.getByRole("button", { name: "Save for later" }).click();
  await expect(approveCard(page)).toContainText("Tip from Jordan R.");
  await expect(approveCard(page)).toContainText(tip);
  await page.getByRole("button", { name: "Approve", exact: true }).click();
  const picker = page.getByRole("dialog", { name: "Add it to Docs" });
  await expect(picker.getByText("Best match")).toBeVisible();
  const best = (await picker.locator(".card.best b").textContent())!.trim();
  await expectClean(page);
  await shot(page, info, "team-approve-suggested");
  await picker.getByRole("button", { name: `File under ${best}` }).click();
  await expect(toast(page)).toContainText(`Approved. It's in Docs under ${best}.`);

  // Undo the filing, then reject the tip, so the board is as seeded.
  await toast(page).getByRole("button", { name: "Undo" }).click();
  await expect(toast(page)).toContainText("Undone.");
  await expect(approveCard(page)).toContainText(tip);
  await page.getByRole("button", { name: "Reject", exact: true }).click();
  await expect(toast(page)).toContainText("Tip rejected.");
});

test("a lead edits an answer before approving it (team mode)", async ({ page }, info) => {
  await open(page, "team");
  await signIn(page, DANA);
  await tab(page, "Approve").click();
  await expect(approveCard(page)).toContainText(SEEDED_ANSWER);
  await page.getByRole("button", { name: "Edit before approving" }).click();
  const box = page.getByRole("textbox", { name: "Answer to save" });
  await expect(box).toHaveValue(SEEDED_ANSWER);
  const edited = `${SEEDED_ANSWER} Torque spec is on page 4. (${info.project.name})`;
  await box.fill(edited);
  await expectButtonGeometry(page);
  await expectClean(page);
  await shot(page, info, "team-approve-edit");
  await page.getByRole("button", { name: "Save to shop notes" }).click();
  await page.getByRole("dialog").locator("button.card").first().click();
  await expect(toast(page)).toContainText("Approved with your edit.");
  // Undo both, so the seeded answer is back as it was.
  await toast(page).getByRole("button", { name: "Undo" }).click();
  await expect(toast(page)).toContainText("Undone.");
  await expect(approveCard(page)).toContainText(SEEDED_ANSWER);
  await expect(approveCard(page)).not.toContainText("page 4");
});

test("board answers never reach Ask", async ({ page }) => {
  await open(page, "team");
  await typeMode(page);
  await ask(page, "team", PLUGS, TARN);
  await expect(latest(page)).not.toContainText(SEEDED_ANSWER);
});
