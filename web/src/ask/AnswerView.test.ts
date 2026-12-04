import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import AnswerView from "./AnswerView.svelte";
import type { AskContext, FailReason, SavedQuestion } from "../lib/operation";
import type { Shown } from "./answer";
import type { AskResponse, Candidate, Source, Thread } from "../lib/types";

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
  const handlers = { onAskAgain: vi.fn(), onDone: vi.fn(), onReask: vi.fn(), onOpenPassage: vi.fn(), onChooseLine: vi.fn() };
  const r = render(AnswerView, { props: { outcome, pilot: "team", ...handlers, ...extra } });
  return { ...r, ...handlers, el: r.container };
}
const text = (el: Element) => el.textContent ?? "";
const buttons = (el: Element) => [...el.querySelectorAll("button")].map((b) => text(b).trim());
const heroText = (el: Element) => text(el.querySelector(".hero")!).replace(/\s+/g, " ").trim();

// Every answer text the board fixtures carry; none may ever render in Ask.
const thread = fx<Thread>("thread");
const BOARD_TEXT = [...thread.answers.map((a) => a.text), fx<{ text: string }>("answer").text];

describe("PASS / RERUN_PASS", () => {
  it("shows what was asked, the document's vehicle, the hero value, the synthetic label and the warnings", () => {
    for (const verdict of ["PASS", "RERUN_PASS"] as const) {
      const { el } = show(answer({ verdict, answer: "Tighten the front caliper bracket bolts to 79 ft-lb, 2 of them." }));
      expect(text(el.querySelector(".asked")!)).toBe(`You asked "${pass.heard}"`);
      expect(heroText(el)).toBe("79 ft-lb");
      expect(el.querySelector(".hero span")!.textContent!.trim()).toBe("ft-lb");
      expect(text(el.querySelector(".for")!)).toBe(`For the ${step.vehicle}`);
      expect(text(el)).toContain("Invented test value");
      const warnings = el.querySelectorAll(".panel.signal");
      expect(warnings.length).toBe(pass.warnings.length);
      expect(text(warnings[0])).toContain(pass.warnings[0]);
      cleanup();
    }
  });

  it("the hero is the single checked value, and the full answer sits under it", () => {
    const { el } = show(answer({}));
    expect(heroText(el)).toBe("79 ft-lb");
    expect(text(el.querySelector(".detail")!)).toBe(pass.answer);
  });

  it("no hero with two distinct values, or with a count that is not a unit: the answer is shown large", () => {
    for (const a of ["Tighten to 79 ft-lb, then to 90 ft-lb.", "Tighten the 2 bolts evenly."]) {
      const { el } = show(answer({ answer: a }));
      expect(el.querySelector(".hero")).toBeNull();
      expect(text(el.querySelector(".big")!)).toBe(a);
      cleanup();
    }
  });

  it("FAIL and QUOTED never show a hero, even when the text holds one value", () => {
    for (const verdict of ["FAIL", "QUOTED"] as const) {
      const { el } = show(answer({ verdict, answer: "Tighten the bolts to 79 ft-lb." }));
      expect(el.querySelector(".hero")).toBeNull();
      cleanup();
    }
  });

  it("the source link opens the passage", async () => {
    const h = show(answer({}));
    await fireEvent.click(screen.getByRole("button", { name: /Front brake pad replacement › 5\. Fit new pads/ }));
    expect(h.onOpenPassage).toHaveBeenCalledWith("front-brake-pads#6");
  });

  it("a shop-wide document names no vehicle", () => {
    const { el } = show(answer({ vehicle: null, sources: [src({ vehicle: "all vehicles" })] }, q("jack", ctx(null))));
    expect(el.querySelector(".for")).toBeNull();
  });

  it("a real (non-synthetic) source carries no synthetic label", () => {
    const { el } = show(answer({ answer: "22 mm.", sources: [src({ synthetic: false })] }));
    expect(text(el)).not.toContain("Invented test value");
  });

  it("no board answer text renders", () => {
    for (const o of [answer({}), answer({ ...fx<AskResponse>("ask-none-board") })]) {
      const { el } = show(o);
      for (const t of BOARD_TEXT) expect(text(el)).not.toContain(t);
      cleanup();
    }
  });
});

describe("QUOTED", () => {
  it("a hazard and a step job get different labels; steps are an ordered list", () => {
    const hz = show(answer({ verdict: "QUOTED", type: "hazard", answer: hazard.section_body, sources: [hazard], warnings: [hazard.section_body] }));
    expect(text(hz.el)).toContain("Safety rule, read word for word");
    expect(text(hz.el)).not.toContain("Steps from the document");
    const panels = hz.el.querySelectorAll(".panel.signal");
    expect(panels.length).toBe(1); // its own warning is not repeated
    expect(hz.el.querySelector(".badge")!.classList.contains("signal")).toBe(true); // definitive: yellow
    expect(text(panels[0])).toContain(hazard.section_body);
    cleanup();

    const steps = [1, 2, 3].map((n) => src({ chunk_id: `rear-brake-pads#${n}`, section: `${n}. Step ${n}`, section_body: `Do step ${n}.` }));
    const st = show(answer({ verdict: "QUOTED", type: "task", answer: "x", sources: steps, warnings: [] }));
    expect(screen.getByText("Steps from the document, word for word")).toBeTruthy();
    expect(text(st.el)).not.toContain("Safety rule");
    const items = [...st.el.querySelectorAll("ol > li")].map(text);
    expect(items.length).toBe(3);
    expect(items[0]).toContain("Do step 1.");
  });
});

describe("FAIL", () => {
  it("shows the closest passage on a caution panel", () => {
    const { el } = show(answer({ verdict: "FAIL", answer: step.section_body }));
    expect(screen.getByText("Unconfirmed, closest passage").classList.contains("caution")).toBe(true); // not definitive: orange
    expect(text(el.querySelector(".panel.caution")!)).toContain(step.section_body);
    expect(el.querySelector(".hero")).toBeNull();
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
    ["busy", failed("busy"), "Busy, try again in a moment", /still finishing another question/],
  ];
  const common = async (h: ReturnType<typeof show>) => {
    expect(text(h.el)).toContain('"lug nut torque"');
    expect(text(h.el)).toContain("Your question is kept.");
    expect(buttons(h.el)).toEqual(["Dismiss", "Ask again"]);
    expect(text(h.el)).not.toMatch(/Send to the shop|board/i);
    await fireEvent.click(screen.getByText("Ask again"));
    expect(h.onAskAgain).toHaveBeenCalledTimes(1);
    await fireEvent.click(screen.getByText("Dismiss"));
    expect(h.onDone).toHaveBeenCalledTimes(1);
  };
  for (const [name, outcome] of outages) {
    it(`${name}: red outage, keeps the question, Dismiss and Ask again, no board actions`, async () => {
      const h = show(outcome);
      expect(screen.getByText("Couldn't reach the answer service")).toBeTruthy();
      expect(screen.getByText("This isn't a no, it just didn't finish. Your question is kept.")).toBeTruthy();
      expect(h.el.querySelector(".badge.danger")).toBeTruthy();
      await common(h);
    });
  }
  for (const [name, outcome, label, body] of neutral) {
    it(`${name}: neutral status, never the red outage`, async () => {
      const h = show(outcome);
      expect(screen.getByText(label)).toBeTruthy();
      expect(screen.getByText(body)).toBeTruthy();
      expect(screen.queryByText("Couldn't reach the answer service")).toBeNull();
      expect(h.el.querySelector(".danger")).toBeNull();
      await common(h);
    });
  }
});
