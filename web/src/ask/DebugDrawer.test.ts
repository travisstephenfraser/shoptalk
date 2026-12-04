import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import { tick } from "svelte";
import DebugDrawer from "./DebugDrawer.svelte";
import Shell from "../Shell.svelte";
import { createSession } from "../lib/session";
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
