import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import AnswerView from "./AnswerView.svelte";
import type { AskContext, FailReason, SavedQuestion } from "../lib/operation";
import type { Shown } from "./answer";
import type { AskResponse, BoardPointer, Candidate, Source, Thread } from "../lib/types";

const FIXTURES = import.meta.glob("../../../tests/fixtures/web/*.json", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
const fx = <T>(name: string): T => JSON.parse(FIXTURES[`../../../tests/fixtures/web/${name}.json`]);

afterEach(cleanup);

const ctx = (vehicle: string | null = "Tarn sedan", mode: AskContext["mode"] = "voice"): AskContext => ({ vehicle, job: null, mode });
const q = (text: string, c: AskContext = ctx()): SavedQuestion => ({ text, context: c });

const pass = fx<AskResponse>("ask-pass");
const step = pass.sources[0];
const src = (over: Partial<Source>): Source => ({ ...step, ...over });
const hazard = src({
  chunk_id: "front-brake-pads#9", section: "Brake dust", type: "hazard",
  section_body: "Never blow brake dust off with compressed air. Wear an N95 respirator while cleaning brake parts.",
});

function answer(over: Partial<AskResponse>, question = q(over.heard ?? pass.heard)): Shown {
  return { kind: "answer", question, response: { ...pass, ...over } };
}
function show(outcome: Shown, extra: Record<string, unknown> = {}) {
  const handlers = {
    onAskAgain: vi.fn(), onReask: vi.fn(), onOpenPassage: vi.fn(), onPostToBoard: vi.fn(),
    onBrowseDocs: vi.fn(), onOpenBoard: vi.fn(), onChooseLine: vi.fn(),
  };
  const r = render(AnswerView, { props: { outcome, pilot: "team", ...handlers, ...extra } });
  return { ...r, ...handlers, el: r.container };
}
const text = (el: Element) => el.textContent ?? "";
const buttons = (el: Element) => [...el.querySelectorAll("button")].map((b) => text(b).trim());

// Every answer text the board fixtures carry; none may ever render in Ask.
const thread = fx<Thread>("thread");
const BOARD_TEXT = [...thread.answers.map((a) => a.text), fx<{ text: string }>("answer").text];

describe("PASS / RERUN_PASS", () => {
  it("shows the hero number and unit, the response's context vehicle, the synthetic label and warnings on yellow stripes", () => {
    for (const verdict of ["PASS", "RERUN_PASS"] as const) {
      const { el } = show(answer({ verdict, answer: "Tighten the front caliper bracket bolts to 79 ft-lb, 2 of them." }));
      const hero = el.querySelector(".st-hero")!;
      expect(text(hero.querySelector(".st-hero-number")!).replace(/\s+/g, " ").trim()).toBe("79 ft-lb");
      expect(hero.querySelector(".st-hero-number span")!.textContent!.trim()).toBe("ft-lb");
      expect(text(hero)).toContain("Invented test value");
      expect(text(el.querySelector(".scope")!)).toContain("Tarn sedan");
      const warnings = el.querySelectorAll(".st-panel.is-signal");
      expect(warnings.length).toBe(2);
      expect(text(warnings[0])).toContain(pass.warnings[0]);
      expect(text(el)).toContain("Heard:");
      expect(text(el)).toContain(`"${pass.heard}"`);
      expect(text(el)).toContain("Front brake pad replacement › 5. Fit new pads and torque");
      cleanup();
    }
  });

  it("the hero is the single checked value of the fixture answer, wherever it sits in the text", () => {
    const { el } = show(answer({}));
    expect(pass.answer).toMatch(/^Tighten the front caliper bracket bolts to 79 ft-lb/);
    expect(text(el.querySelector(".st-hero-number")!).replace(/\s+/g, " ").trim()).toBe("79 ft-lb");
    expect(text(el.querySelector(".st-hero-line")!)).toBe(pass.answer);
  });

  it("no hero with two distinct values, or with a count that is not a unit", () => {
    for (const a of ["Tighten to 79 ft-lb, then to 90 ft-lb.", "Tighten the 2 bolts evenly."]) {
      const { el } = show(answer({ answer: a }));
      expect(el.querySelector(".st-hero-number")).toBeNull();
      expect(text(el.querySelector(".st-hero-line")!)).toBe(a);
      cleanup();
    }
  });

  it("FAIL and QUOTED never show a hero, even when the text holds one value", () => {
    for (const verdict of ["FAIL", "QUOTED"] as const) {
      const { el } = show(answer({ verdict, answer: "Tighten the bolts to 79 ft-lb." }));
      expect(el.querySelector(".st-hero-number")).toBeNull();
      cleanup();
    }
  });

  it("the source link opens the passage", async () => {
    const h = show(answer({}));
    await fireEvent.click(screen.getByRole("button", { name: /Front brake pad replacement › 5\. Fit new pads/ }));
    expect(h.onOpenPassage).toHaveBeenCalledWith("front-brake-pads#6");
  });

  it("shows the request scope and the source's vehicle separately when they differ", () => {
    const { el } = show(answer({ vehicle: null, sources: [src({ vehicle: "all vehicles" })] }, q("jack", ctx(null))));
    const scope = text(el.querySelector(".scope")!);
    expect(scope).toContain("Any vehicle");
    expect(scope).toContain("all vehicles");
  });

  it("a real (non-synthetic) source carries no synthetic label", () => {
    const { el } = show(answer({ answer: "22 mm.", sources: [src({ synthetic: false })] }));
    expect(text(el)).not.toContain("Invented test value");
  });
});

describe("QUOTED", () => {
  it("a hazard and a step job get different labels; steps are an ordered list", () => {
    const hz = show(answer({ verdict: "QUOTED", type: "hazard", answer: hazard.section_body, sources: [hazard], warnings: [hazard.section_body] }));
    expect(screen.getByText("Safety rule · read word for word")).toBeTruthy();
    expect(screen.queryByText("Steps from the document, word for word")).toBeNull();
    const quoted = hz.el.querySelector(".st-panel.is-signal")!;
    expect(text(quoted)).toContain(hazard.section_body);
    expect(hz.el.querySelectorAll(".st-panel.is-signal").length).toBe(1); // its own warning is not repeated
    cleanup();

    const steps = [1, 2, 3].map((n) => src({ chunk_id: `rear-brake-pads#${n}`, section: `${n}. Step ${n}`, section_body: `Do step ${n}.` }));
    const st = show(answer({ verdict: "QUOTED", type: "task", answer: "x", sources: steps, warnings: [] }));
    expect(screen.getByText("Steps from the document, word for word")).toBeTruthy();
    expect(screen.queryByText("Safety rule · read word for word")).toBeNull();
    const items = [...st.el.querySelectorAll("ol > li")].map(text);
    expect(items.length).toBe(3);
    expect(items[0]).toContain("Do step 1.");
  });
});

describe("FAIL", () => {
  it("shows the closest passage on orange caution stripes", () => {
    const { el } = show(answer({ verdict: "FAIL", answer: step.section_body }));
    expect(screen.getByText("Unconfirmed · closest passage")).toBeTruthy();
    expect(text(el.querySelector(".st-panel.is-caution")!)).toContain(step.section_body);
    expect(el.querySelector(".st-hero-number")).toBeNull();
  });
});

describe("NONE", () => {
  const none = (board: BoardPointer | null) =>
    answer({ verdict: "NONE", answer: "", sources: [], warnings: [], board, heard: "rear wheel bearing nut torque" });
  const pointer = (status: BoardPointer["status"], identical: boolean): BoardPointer => ({ post_id: 2, severity: "high", status, identical });

  it("plain: Post to board and Browse docs, equal, in one .st-actions", () => {
    const { el } = show(none(null));
    expect(screen.getByText("Not in your shop's documents")).toBeTruthy();
    const rows = el.querySelectorAll(".st-actions");
    expect(rows.length).toBe(1);
    expect(rows[0].classList.contains("is-single")).toBe(false);
    expect(buttons(rows[0])).toEqual(["Post to board", "Browse docs"]);
  });

  it("an identical pointer replaces Post with Open on board and says the thread's state", async () => {
    const lines = {
      open: "On the board · no answer yet",
      answered: "On the board · answered, not approved",
      approved: "On the board · a lead approved an answer",
    } as const;
    for (const status of ["open", "answered", "approved"] as const) {
      const h = show(none(pointer(status, true)));
      expect(screen.getByText(lines[status])).toBeTruthy();
      for (const other of Object.values(lines)) if (other !== lines[status]) expect(screen.queryByText(other)).toBeNull();
      const row = h.el.querySelector(".st-actions")!;
      expect(buttons(row)).toEqual(["Open on board", "Browse docs"]);
      expect(screen.queryByText("Post to board")).toBeNull();
      await fireEvent.click(screen.getByText("Open on board"));
      expect(h.onOpenBoard).toHaveBeenCalledWith(2);
      cleanup();
    }
  });

  it("the shipped identical fixture renders as an approved thread", () => {
    show(answer({ ...fx<AskResponse>("ask-none-board") }, q("weather zeppelin radar")));
    expect(screen.getByText("On the board · a lead approved an answer")).toBeTruthy();
  });

  it("a post made from this answer turns Post to board into Open on board for that post", async () => {
    const posted: BoardPointer = { post_id: 7, severity: "high", status: "open", identical: true };
    const h = show(none(pointer("approved", false)), { posted });
    expect(screen.getByText("On the board · no answer yet")).toBeTruthy();
    expect(screen.queryByText("A related question is on the board")).toBeNull();
    expect(buttons(h.el.querySelector(".st-actions")!)).toEqual(["Open on board", "Browse docs"]);
    await fireEvent.click(screen.getByText("Open on board"));
    expect(h.onOpenBoard).toHaveBeenCalledWith(7);
  });

  it("a related pointer keeps Post to board", async () => {
    const h = show(none(pointer("approved", false)));
    expect(screen.getByText("A related question is on the board")).toBeTruthy();
    expect(buttons(h.el.querySelector(".st-actions")!)).toEqual(["Post to board", "Browse docs"]);
    await fireEvent.click(screen.getByText("Post to board"));
    expect(h.onPostToBoard).toHaveBeenCalledTimes(1);
    expect(h.onPostToBoard.mock.calls[0][0]).toMatchObject({ text: "rear wheel bearing nut torque" });
  });

  it("Browse docs passes the missed question and its vehicle", async () => {
    const h = show(none(null));
    await fireEvent.click(screen.getByText("Browse docs"));
    expect(h.onBrowseDocs.mock.calls[0][0]).toMatchObject({ text: "rear wheel bearing nut torque", context: { vehicle: "Tarn sedan" } });
  });

  it("no board answer text renders in any fixture", () => {
    const outcomes: Shown[] = [
      none(pointer("open", true)), none(pointer("answered", true)), none(pointer("approved", true)),
      none(pointer("approved", false)), answer({ ...fx<AskResponse>("ask-none-board") }), answer({}),
    ];
    for (const o of outcomes) {
      const { el } = show(o);
      for (const t of BOARD_TEXT) expect(text(el)).not.toContain(t);
      cleanup();
    }
  });
});

describe("candidates", () => {
  const cand = (doc: string, vehicle: string, section = "5. Fit new pads and torque"): Candidate => ({
    doc, title: doc.startsWith("rear") ? "Rear brake pad replacement" : "Front brake pad replacement", vehicle, section, chunk_id: `${doc}#6`,
  });
  const chooser = (candidates: Candidate[], c: AskContext = ctx(null)) =>
    answer({ verdict: "NONE", answer: "", sources: [], candidates, vehicle: c.vehicle }, q("what is the lug nut torque", c));
  const tiles = (el: Element) => [...el.querySelectorAll<HTMLButtonElement>(".st-tile")];

  it("vehicle-only candidates: the fixture asks which vehicle, and a tile re-asks with that vehicle", async () => {
    const fixture = fx<AskResponse>("ask-candidates");
    const h = show(answer({ ...fixture }, q(fixture.heard, ctx(null, "voice"))));
    expect(screen.getByText("Which vehicle are you on?")).toBeTruthy();
    const t = tiles(h.el);
    expect(t.length).toBe(2);
    expect(text(t[1])).toContain("Larch pickup");
    expect(text(t[1])).toContain("Front brake pad replacement");
    expect(text(t[1])).toContain("5. Fit new pads and torque");
    await fireEvent.click(t[1]);
    expect(h.onReask).toHaveBeenCalledWith({ text: fixture.heard, context: { vehicle: "Larch pickup", job: null, mode: "voice" } });
    expect(h.onOpenPassage).not.toHaveBeenCalled();
  });

  it("a re-ask keeps the matched catalog line it was sent with", async () => {
    const fixture = fx<AskResponse>("ask-candidates");
    const question = { text: "How tight do the front caliper bracket bolts go?", context: ctx(null), sent: fixture.heard };
    const h = show(answer({ ...fixture }, question), { pilot: "session" });
    await fireEvent.click(tiles(h.el)[0]);
    expect(h.onReask).toHaveBeenCalledWith({ ...question, context: { vehicle: "Tarn sedan", job: null, mode: "voice" } });
  });

  it("no number on any tile", () => {
    const { el } = show(chooser([cand("front-brake-pads", "Tarn sedan"), cand("front-brake-pads-larch", "Larch pickup")]));
    for (const t of tiles(el)) expect(text(t)).not.toMatch(/ft-lb|\b(79|129|76)\b/);
    expect(el.querySelector(".st-hero-number")).toBeNull();
  });

  it("mixed vehicle and side: only the vehicle with one scope re-asks; the others open the passage and ask for the side", async () => {
    const h = show(chooser([cand("front-brake-pads", "Tarn sedan"), cand("rear-brake-pads", "Tarn sedan"), cand("front-brake-pads-larch", "Larch pickup")]));
    expect(screen.getByText("Which one are you working on?")).toBeTruthy();
    const [tarnFront, tarnRear, larch] = tiles(h.el);
    await fireEvent.click(tarnFront);
    await fireEvent.click(tarnRear);
    expect(h.onReask).not.toHaveBeenCalled();
    expect(h.onOpenPassage.mock.calls.map((c) => c[0])).toEqual(["front-brake-pads#6", "rear-brake-pads#6"]);
    expect(text(h.el)).toMatch(/name the side or the job/i);
    await fireEvent.click(larch);
    expect(h.onReask).toHaveBeenCalledWith({ text: "what is the lug nut torque", context: { vehicle: "Larch pickup", job: null, mode: "voice" } });
  });

  it("an all-vehicles candidate stays in every vehicle's scope, so that vehicle cannot re-ask", async () => {
    const h = show(chooser([cand("front-brake-pads", "Tarn sedan"), cand("lift-operation", "all vehicles")]));
    expect(screen.getByText("Which one are you working on?")).toBeTruthy();
    for (const t of tiles(h.el)) await fireEvent.click(t);
    expect(h.onReask).not.toHaveBeenCalled();
    expect(h.onOpenPassage).toHaveBeenCalledTimes(2);
  });

  it("never repeats an ambiguous request with identical context", async () => {
    // Same vehicle already set: re-asking with it would return the same chooser.
    const same = show(chooser([cand("front-brake-pads", "Tarn sedan"), cand("rear-brake-pads", "Tarn sedan")], ctx("Tarn sedan")));
    for (const t of tiles(same.el)) await fireEvent.click(t);
    expect(same.onReask).not.toHaveBeenCalled();
    cleanup();
    const set = show(chooser([cand("front-brake-pads", "Tarn sedan"), cand("front-brake-pads-larch", "Larch pickup")], ctx("Tarn sedan")));
    const [tarn, larch] = tiles(set.el);
    await fireEvent.click(tarn);
    expect(set.onReask).not.toHaveBeenCalled();
    await fireEvent.click(larch);
    expect(set.onReask).toHaveBeenCalledWith(expect.objectContaining({ context: expect.objectContaining({ vehicle: "Larch pickup" }) }));
  });

  it("in session mode the side prompt offers a catalog line", async () => {
    const h = show(chooser([cand("front-brake-pads", "Tarn sedan"), cand("rear-brake-pads", "Tarn sedan")]), { pilot: "session" });
    expect(text(h.el)).toMatch(/scripted line/i);
    await fireEvent.click(screen.getByText("Choose a scripted line"));
    expect(h.onChooseLine).toHaveBeenCalledTimes(1);
  });

  it("candidates take precedence over a board pointer", () => {
    show(answer({ verdict: "NONE", candidates: [cand("front-brake-pads", "Tarn sedan"), cand("front-brake-pads-larch", "Larch pickup")], board: { post_id: 1, severity: "low", status: "open", identical: true } }));
    expect(screen.getByText("Which vehicle are you on?")).toBeTruthy();
    expect(screen.queryByText("On the board · no answer yet")).toBeNull();
  });
});

describe("ERROR and cancelled", () => {
  const failed = (reason: FailReason): Shown => ({ kind: "failed", question: q("lug nut torque"), reason });
  const outages: [string, Shown][] = [
    ["HTTP failure", failed("http")],
    ["network failure", failed("network")],
    ["200 ERROR", answer({ verdict: "ERROR", answer: "", sources: [], error: { code: "internal_error", message: "x" }, board: { post_id: 3, severity: "low", status: "open", identical: true } }, q("lug nut torque"))],
  ];
  // Codex frontend review P1 #12 (Travis, 2026-11-10): red is for an outage only. Busy and the
  // worker's own Cancel get a neutral status with accurate copy; the question is still kept.
  const neutral: [string, Shown, string, RegExp][] = [
    ["cancellation", failed("cancelled"), "Cancelled", /You stopped this question/],
    ["cancelled response", answer({ verdict: "NONE", cancelled: true, answer: "", sources: [] }, q("lug nut torque")), "Cancelled", /You stopped this question/],
    ["busy", failed("busy"), "Busy, try again in a moment.", /still finishing another question/],
  ];
  const common = async (h: ReturnType<typeof show>) => {
    expect(text(h.el)).toContain('"lug nut torque"');
    expect(text(h.el)).toContain("Your question is kept.");
    const rows = h.el.querySelectorAll(".st-actions");
    expect(rows.length).toBe(1);
    expect(rows[0].classList.contains("is-single")).toBe(true);
    expect(buttons(h.el)).toEqual(["Ask again"]);
    expect(text(h.el)).not.toMatch(/Post to board|Browse docs|Open on board|On the board/);
    await fireEvent.click(screen.getByText("Ask again"));
    expect(h.onAskAgain).toHaveBeenCalledTimes(1);
  };
  for (const [name, outcome] of outages) {
    it(`${name}: red outage, keeps the question, one full-width Ask again, no board actions`, async () => {
      const h = show(outcome);
      expect(screen.getByText("Couldn't reach the answer service")).toBeTruthy();
      expect(screen.getByText("This isn't a no, it just didn't finish. Your question is kept.")).toBeTruthy();
      expect(h.el.querySelector(".st-status.is-danger")).toBeTruthy();
      await common(h);
    });
  }
  for (const [name, outcome, label, body] of neutral) {
    it(`${name}: neutral status, never the red outage`, async () => {
      const h = show(outcome);
      expect(screen.getByText(label)).toBeTruthy();
      expect(screen.getByText(body)).toBeTruthy();
      expect(screen.queryByText("Couldn't reach the answer service")).toBeNull();
      expect(h.el.querySelector(".is-danger")).toBeNull();
      await common(h);
    });
  }
});
