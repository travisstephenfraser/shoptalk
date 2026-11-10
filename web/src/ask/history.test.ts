import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import { tick } from "svelte";
import HistoryList from "./HistoryList.svelte";
import AskScreen from "./AskScreen.svelte";
import DebugDrawer from "./DebugDrawer.svelte";
import Shell from "../Shell.svelte";
import { createSession } from "../lib/session";
import type { SavedQuestion } from "../lib/operation";
import type { ShellApi } from "../shell";
import type { AskResponse, DebugInfo } from "../lib/types";

const FIXTURES = import.meta.glob("../../../tests/fixtures/web/*.json", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
const fx = <T>(name: string): T => JSON.parse(FIXTURES[`../../../tests/fixtures/web/${name}.json`]);

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

async function flush() {
  for (let i = 0; i < 12; i++) {
    await Promise.resolve();
    await tick();
  }
}
const text = (el: Element | null) => el?.textContent ?? "";

const PASS = fx<AskResponse>("ask-pass");
const q = (t: string, vehicle: string | null, job: string | null = null): SavedQuestion => ({ text: t, context: { vehicle, job, mode: "type" } });

describe("history", () => {
  it("history_keeps_saved_context: the scope each question was asked in, newest first", () => {
    const session = createSession(null);
    session.setVehicle("Tarn sedan");
    session.addHistory(q("front caliper bolts", "Tarn sedan", "front-brake-pads"), { ...PASS, answer: "Front caliper bracket bolts take 79 ft-lb." });
    session.setVehicle("Larch pickup"); // the session moves on
    session.addHistory(q("larch oil drain plug", "Larch pickup"), { ...PASS, request_id: "r2", answer: "Tighten the plug to 20 ft-lb.", sources: [] });
    const { container } = render(HistoryList, { props: { entries: session.get().history } });
    const rows = [...container.querySelectorAll(".st-history")];
    expect(rows.length).toBe(2);
    expect(text(rows[0])).toContain("larch oil drain plug");
    expect(text(rows[0])).toContain("Larch pickup");
    expect(text(rows[1])).toContain("front caliper bolts");
    expect(text(rows[1])).toContain("Tarn sedan");
    expect(text(rows[1])).not.toContain("Larch pickup");
    expect(text(rows[1])).toContain("Front brake pad replacement"); // the job it was asked about
    // each row leads with the number
    expect(text(rows[1].querySelector(".st-history-a"))).toContain("79");
    expect(text(rows[1].querySelector(".st-history-a"))).toContain("ft-lb");
  });

  it("only PASS and RERUN_PASS may show a number; every other verdict gets its label", () => {
    const lead = "Tighten the front caliper bracket bolts to 79 ft-lb, 2 of them.";
    const row = (r: Partial<AskResponse>) => {
      const session = createSession(null);
      session.addHistory(q("x", "Tarn sedan"), { ...PASS, answer: lead, ...r });
      const { container } = render(HistoryList, { props: { entries: session.get().history } });
      const t = text(container.querySelector(".st-history-a"));
      cleanup();
      return t;
    };
    expect(row({ verdict: "PASS" })).toBe("79 ft-lb");
    expect(row({ verdict: "RERUN_PASS" })).toBe("79 ft-lb");
    expect(row({ verdict: "FAIL" })).toBe("Unconfirmed");
    expect(row({ verdict: "QUOTED", type: "hazard" })).toBe("Safety rule");
    expect(row({ verdict: "QUOTED", type: "step", answer: "Do 2 of the 3 bolts first." })).toBe("Steps");
    expect(row({ verdict: "NONE", answer: "" })).toBe("Not in docs");
    expect(row({ verdict: "ERROR" })).toBe("Didn't finish");
    // two distinct values, or a count that is not a unit, give no number
    expect(row({ verdict: "PASS", answer: "Tighten to 79 ft-lb, then 90 ft-lb." })).toBe("Answered");
    expect(row({ verdict: "PASS", answer: "Tighten the 2 bolts evenly." })).toBe("Answered");
    // FAIL and QUOTED never read a value, even with one in the text
    expect(row({ verdict: "FAIL", answer: "Tighten to 79 ft-lb." })).toBe("Unconfirmed");
  });

  it("synthetic values carry the Invented test value label", () => {
    const session = createSession(null);
    session.addHistory(q("front caliper bolts", "Tarn sedan"), PASS);
    const { container } = render(HistoryList, { props: { entries: session.get().history } });
    expect(text(container)).toContain("Invented test value");
  });

  it("Open on board for an entry that was posted; none for one that was not", async () => {
    const session = createSession(null);
    session.addHistory(q("a", "Tarn sedan"), { ...PASS, request_id: "r-a" });
    session.addHistory(q("b", "Tarn sedan"), { ...PASS, request_id: "r-b" });
    session.markPosted("r-a", { post_id: 7, severity: "high", status: "open", identical: true });
    const onOpenBoard = vi.fn();
    const { container } = render(HistoryList, { props: { entries: session.get().history, onOpenBoard } });
    const rows = [...container.querySelectorAll(".st-history")];
    expect(screen.getAllByText("Open on board").length).toBe(1);
    expect(rows[1].textContent).toContain("Open on board");
    await fireEvent.click(screen.getByText("Open on board"));
    expect(onOpenBoard).toHaveBeenCalledWith(7);
  });

  it("an error result is its own row style, not a number", () => {
    const session = createSession(null);
    session.addHistory(q("front caliper bolts", "Tarn sedan"), {
      ...PASS, verdict: "ERROR", answer: "", sources: [], citations: [], error: { code: "internal_error", message: "x" },
    });
    session.addHistory(q("cancelled one", "Tarn sedan"), { ...PASS, request_id: "r3", cancelled: true, answer: "", sources: [] });
    const { container } = render(HistoryList, { props: { entries: session.get().history } });
    const rows = [...container.querySelectorAll(".st-history")];
    for (const row of rows) {
      expect(text(row.querySelector(".st-history-a"))).toBe("Didn't finish");
      expect(row.classList.contains("is-error")).toBe(true);
    }
    expect(text(container)).not.toContain("Invented test value");
  });

  it("history_reopens_answer: a row's Open answer shows the stored answer and scope, with no new Ask", async () => {
    // Codex frontend review P1 #8: saved answers could not be reopened from History.
    const session = createSession(null);
    session.setVehicle("Tarn sedan");
    session.addHistory(q("front caliper bolts", "Tarn sedan", "front-brake-pads"), { ...PASS, request_id: "r-old" });
    session.markPosted("r-old", { post_id: 7, severity: "high", status: "open", identical: true });
    session.setVehicle("Larch pickup"); // the session moves on
    session.addHistory(q("larch oil drain plug", "Larch pickup"), {
      ...PASS, request_id: "r-new", vehicle: "Larch pickup", answer: "Tighten the plug to 20 ft-lb.", sources: [], citations: [],
    });
    let release!: (r: AskResponse) => void;
    const api = {
      mode: vi.fn(async () => ({ mode: "team" as const })),
      vocabulary: vi.fn(async () => ({ parts: [] })),
      script: vi.fn(async () => fx("script")),
      ask: vi.fn(() => new Promise<AskResponse>((r) => (release = r))),
      transcribe: vi.fn(),
      cancel: vi.fn(async (id: string) => ({ request_id: id, cancelled: false })),
    };
    const recorder = { start: vi.fn(async () => {}), stop: vi.fn(async () => new Blob()), discard: vi.fn() };
    const onOpenBoard = vi.fn();
    const { container } = render(AskScreen, { props: { api: api as never, recorder, session, onOpenBoard } });
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "History · 2" }));
    const rows = () => [...container.querySelectorAll(".st-history")];
    expect(rows().length).toBe(2);
    const openOf = (row: Element) => row.querySelector<HTMLButtonElement>("button.open")!;

    // The Board button still does its own thing, and stays on History.
    await fireEvent.click(screen.getByRole("button", { name: "Open on board" }));
    expect(onOpenBoard).toHaveBeenCalledWith(7);
    expect(rows().length).toBe(2);

    // A real, named, focusable button per row, separate from the Board button.
    const older = openOf(rows()[1]);
    expect(older.tagName).toBe("BUTTON");
    expect(older.type).toBe("button");
    expect(older.disabled).toBe(false);
    expect(older.getAttribute("aria-label")).toBe("Open answer: front caliper bolts");
    expect(rows()[1].querySelectorAll("button").length).toBe(2);
    older.focus();
    expect(document.activeElement).toBe(older);
    await fireEvent.click(older);
    await flush();
    expect(rows().length).toBe(0); // History closes
    expect(text(container.querySelector(".st-hero-line"))).toBe(PASS.answer);
    expect(container.querySelector(".st-source button.link")).toBeTruthy(); // its source
    expect(text(container.querySelector(".scope"))).toContain("Tarn sedan"); // its request scope
    expect(text(container)).toContain('"front caliper bolts"');
    expect(api.ask).not.toHaveBeenCalled();
    expect(session.get().history.length).toBe(2); // reopening adds nothing
    expect(session.get().vehicle).toBe("Larch pickup"); // nor moves the session

    // The newer row reopens its own answer.
    await fireEvent.click(screen.getByRole("button", { name: "History · 2" }));
    await fireEvent.click(openOf(rows()[0]));
    await flush();
    expect(text(container.querySelector(".st-hero-line"))).toBe("Tighten the plug to 20 ft-lb.");
    expect(api.ask).not.toHaveBeenCalled();

    // While a question is in flight, a stored answer cannot replace it.
    session.setMode("type");
    await flush();
    await fireEvent.input(screen.getByLabelText("Question"), { target: { value: "rear caliper bolts" } });
    await fireEvent.click(screen.getByLabelText("Send"));
    await flush();
    expect(api.ask).toHaveBeenCalledTimes(1);
    await fireEvent.click(screen.getByRole("button", { name: "History · 2" }));
    expect(openOf(rows()[0]).disabled).toBe(true);
    release({ ...PASS, request_id: "r-3" });
    await flush();
  });

  it("is empty-state safe", () => {
    const { container } = render(HistoryList, { props: { entries: [] } });
    expect(text(container)).toContain("No questions yet");
  });
});

describe("debug drawer", () => {
  const DEBUG = PASS.debug as DebugInfo;

  it("shows verdict, severity, pick, probabilities, shortlist, timings, costs and hashes", () => {
    const { container } = render(DebugDrawer, { props: { response: { ...PASS, severity: "medium" }, onClose: () => {} } });
    const t = text(container);
    expect(t).toContain("PASS");
    expect(t).toContain("medium");
    expect(t).toContain("front-brake-pads#6");
    expect(t).toContain("pick.type");
    expect(t).toContain("12"); // shortlist
    expect(t).toContain("generate");
    expect(t).toContain("$0.0040");
    expect(t).toContain(DEBUG.prompt_hash);
    expect(t).toContain(DEBUG.config_hash);
    expect(t).toContain(DEBUG.corpus_hash);
  });

  it("debug_unknown_cost: unknown is not $0", () => {
    const debug: DebugInfo = {
      ...DEBUG,
      costs: [{ stage: "pick", cost_usd: 0 }, { stage: "generate", cost_usd: null }],
      total_cost_usd: null,
    };
    const { container } = render(DebugDrawer, { props: { response: { ...PASS, debug }, onClose: () => {} } });
    const rows = [...container.querySelectorAll(".cost")];
    const byStage = (s: string) => text(rows.find((r) => text(r).includes(s))!);
    expect(byStage("pick")).toContain("$0.0000");
    expect(byStage("pick")).not.toContain("unknown");
    expect(byStage("generate")).toContain("unknown");
    expect(byStage("generate")).not.toContain("$");
    expect(byStage("total")).toContain("unknown");
  });

  it("debug_retry_costs: a RERUN_PASS with one generate row per attempt renders both rows", () => {
    const debug: DebugInfo = {
      ...DEBUG,
      costs: [{ stage: "pick", cost_usd: 0 }, { stage: "generate", cost_usd: 0.004 }, { stage: "generate", cost_usd: 0.005 }],
      total_cost_usd: 0.009,
    };
    const { container } = render(DebugDrawer, { props: { response: { ...PASS, verdict: "RERUN_PASS", debug }, onClose: () => {} } });
    const generate = [...container.querySelectorAll(".cost")].filter((r) => text(r).includes("generate"));
    expect(generate.length).toBe(2);
    expect(text(generate[0])).toContain("$0.0040");
    expect(text(generate[1])).toContain("$0.0050");
  });

  it("says so when the answer carries no debug data, and closes", async () => {
    const onClose = vi.fn();
    const { container } = render(DebugDrawer, { props: { response: { ...PASS, debug: null }, onClose } });
    expect(text(container)).toContain("No debug data");
    await fireEvent.click(screen.getByText("Close"));
    expect(onClose).toHaveBeenCalled();
  });

  it("Escape closes; focus moves in on open", async () => {
    const onClose = vi.fn();
    render(DebugDrawer, { props: { response: PASS, onClose } });
    await flush();
    const dlg = screen.getByRole("dialog", { name: "Debug" });
    expect(dlg.contains(document.activeElement)).toBe(true);
    await fireEvent.keyDown(dlg, { key: "Escape" });
    expect(onClose).toHaveBeenCalled();
  });

  it("Tab stays inside the open drawer, forwards and back", async () => {
    render(DebugDrawer, { props: { response: PASS, onClose: () => {} } });
    await flush();
    const dlg = screen.getByRole("dialog", { name: "Debug" });
    const close = screen.getByRole("button", { name: "Close" });
    const outside = document.createElement("button");
    document.body.append(outside);
    try {
      for (const [from, shiftKey] of [[dlg, false], [dlg, true], [close, false], [close, true], [outside, false], [outside, true]] as const) {
        from.focus();
        const ev = new KeyboardEvent("keydown", { key: "Tab", shiftKey, bubbles: true, cancelable: true });
        from.dispatchEvent(ev);
        expect(ev.defaultPrevented, `Tab${shiftKey ? "+Shift" : ""} from ${from === dlg ? "drawer" : from === close ? "Close" : "outside"}`).toBe(true);
        expect(dlg.contains(document.activeElement)).toBe(true);
      }
    } finally {
      outside.remove();
    }
  });

  it("opens on a 600 ms long-press of the wordmark, not on a short one", async () => {
    vi.useFakeTimers();
    const session = createSession(null);
    const api = {
      mode: vi.fn(async () => ({ mode: "team" as const })), vehicles: vi.fn(async () => ({ vehicles: [] })),
      vocabulary: vi.fn(async () => ({ parts: [] })), script: vi.fn(async () => fx("script")),
      docs: vi.fn(async () => ({ documents: [] })), posts: vi.fn(async () => ({ posts: [] })),
      signin: vi.fn(), signout: vi.fn(), ask: vi.fn(), transcribe: vi.fn(), cancel: vi.fn(),
    };
    const recorder = { start: vi.fn(async () => {}), stop: vi.fn(async () => new Blob()), discard: vi.fn() };
    render(Shell, { props: { api: api as unknown as ShellApi, recorder, session, pollMs: 1e9 } });
    await vi.advanceTimersByTimeAsync(0);
    const mark = screen.getByText("ShopTalk");
    await fireEvent.pointerDown(mark);
    await vi.advanceTimersByTimeAsync(300);
    await fireEvent.pointerUp(mark);
    await vi.advanceTimersByTimeAsync(600);
    expect(screen.queryByRole("dialog", { name: "Debug" })).toBeNull();
    await fireEvent.pointerDown(mark);
    await vi.advanceTimersByTimeAsync(599);
    expect(screen.queryByRole("dialog", { name: "Debug" })).toBeNull();
    await vi.advanceTimersByTimeAsync(2);
    expect(screen.getByRole("dialog", { name: "Debug" })).toBeTruthy();
    await fireEvent.pointerUp(mark);
    await fireEvent.keyDown(screen.getByRole("dialog", { name: "Debug" }), { key: "Escape" });
    await vi.advanceTimersByTimeAsync(0);
    expect(screen.queryByRole("dialog", { name: "Debug" })).toBeNull();
    expect(document.activeElement).toBe(mark); // focus returns to the wordmark
  });

  it("opens from the keyboard: the wordmark is a button that Enter or Space opens", async () => {
    const session = createSession(null);
    const api = {
      mode: vi.fn(async () => ({ mode: "team" as const })), vehicles: vi.fn(async () => ({ vehicles: [] })),
      vocabulary: vi.fn(async () => ({ parts: [] })), script: vi.fn(async () => fx("script")),
      docs: vi.fn(async () => ({ documents: [] })), posts: vi.fn(async () => ({ posts: [] })),
      signin: vi.fn(), signout: vi.fn(), ask: vi.fn(), transcribe: vi.fn(), cancel: vi.fn(),
    };
    const recorder = { start: vi.fn(async () => {}), stop: vi.fn(async () => new Blob()), discard: vi.fn() };
    render(Shell, { props: { api: api as unknown as ShellApi, recorder, session, pollMs: 1e9 } });
    await flush();
    const mark = screen.getByRole("button", { name: "ShopTalk" });
    expect(mark.tagName).toBe("BUTTON");
    expect(mark.getAttribute("aria-haspopup")).toBe("dialog");
    // A click alone (a short tap) does not open it: the pointer path stays the long-press.
    await fireEvent.click(mark);
    await flush();
    expect(screen.queryByRole("dialog", { name: "Debug" })).toBeNull();
    for (const key of ["Enter", " "]) {
      mark.focus();
      await fireEvent.keyDown(mark, { key });
      await flush();
      const dlg = screen.getByRole("dialog", { name: "Debug" });
      expect(dlg.contains(document.activeElement)).toBe(true);
      await fireEvent.keyDown(dlg, { key: "Escape" });
      await flush();
      expect(screen.queryByRole("dialog", { name: "Debug" })).toBeNull();
      expect(document.activeElement).toBe(mark);
    }
  });
});
