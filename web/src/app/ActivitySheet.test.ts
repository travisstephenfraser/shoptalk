import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import { tick } from "svelte";
import ActivitySheet from "./ActivitySheet.svelte";
import type { ActivityEntry, Employee } from "../lib/types";

afterEach(cleanup);

async function flush() {
  for (let i = 0; i < 8; i++) {
    await Promise.resolve();
    await tick();
  }
}
const ME: Employee = { id: "4417", name: "Jordan R.", role: "technician", bay: "Bay 3" };
const NOW = Date.parse("2026-11-10T18:00:00Z");
const entry = (id: number, kind: ActivityEntry["kind"], created_at: string, over: Partial<ActivityEntry> = {}): ActivityEntry => ({
  id, kind, created_at, post_id: null, answer_id: null, note_id: null, doc: null, question: `q${id}`, status: null,
  text: null, edited: false, undone: false, undo_of: null, undoable: true, blocked: null, ...over,
});

function show(entries: ActivityEntry[]) {
  const api = { activity: vi.fn(async () => ({ entries })), undo: vi.fn(async () => entries[0]) };
  const h = { onSwitch: vi.fn(), onTrack: vi.fn(), onChanged: vi.fn(), onBack: vi.fn() };
  const r = render(ActivitySheet, { props: { api, me: ME, clockNow: () => NOW, ...h } });
  return { ...r, api, ...h };
}

describe("ActivitySheet", () => {
  it("groups by day, newest first, even when ids and times disagree", async () => {
    // Ids newest-first, but times out of order (as backdated seeds are): one group per day.
    const r = show([
      entry(3, "question", "2026-11-10T09:00:00Z"),
      entry(2, "answer", "2026-11-09T09:00:00Z"),
      entry(1, "answer", "2026-11-10T08:00:00Z"),
    ]);
    await flush();
    const days = [...r.container.querySelectorAll(".day")].map((d) => d.textContent!.trim());
    expect(days).toEqual(["Today", "Yesterday"]);
    expect(screen.getByText("You asked the shop")).toBeTruthy();
    expect(screen.getAllByText("You answered a question").length).toBe(2);
  });

  it("Undo reverts the change, tells the shell and reloads", async () => {
    const r = show([entry(5, "answer", "2026-11-10T09:00:00Z")]);
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Undo: You answered a question" }));
    await flush();
    expect(r.api.undo).toHaveBeenCalledWith(5);
    expect(r.onChanged).toHaveBeenCalledWith("Undone.");
    expect(r.api.activity).toHaveBeenCalledTimes(2);
  });

  it("says so when there is nothing yet, and Switch person goes to the shell", async () => {
    const r = show([]);
    await flush();
    expect(screen.getByText(/Nothing yet/)).toBeTruthy();
    await fireEvent.click(screen.getByRole("button", { name: "Switch person" }));
    expect(r.onSwitch).toHaveBeenCalled();
  });
});
