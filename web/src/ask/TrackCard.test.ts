import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/svelte";
import TrackCard from "./TrackCard.svelte";
import type { Status, Thread } from "../lib/types";

const FIXTURES = import.meta.glob("../../../tests/fixtures/web/*.json", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
const fx = <T>(name: string): T => JSON.parse(FIXTURES[`../../../tests/fixtures/web/${name}.json`]);

afterEach(cleanup);

const thread = fx<Thread>("thread");

function show(status: Status, t: Thread = thread, meId: string | null = null) {
  const api = { post: vi.fn(async () => t) };
  const onOpen = vi.fn();
  const r = render(TrackCard, { props: { api, postId: t.id, question: t.question, status, answerCount: t.answers.length, meId, onOpen } });
  return { ...r, api, onOpen, el: r.container };
}
const on = (el: Element) => [...el.querySelectorAll(".bars i.on")].length;

describe("TrackCard", () => {
  it("an open question: one bar, waiting, and no reply shown", async () => {
    const h = show("open", { ...thread, answers: [], approval: null, status: "open" });
    expect(screen.getByText("Waiting for an answer")).toBeTruthy();
    expect(on(h.el)).toBe(1);
    await waitFor(() => expect(h.api.post).toHaveBeenCalled());
    expect(screen.getByText(/You'll see the answer here/)).toBeTruthy();
  });

  it("an answered question shows who answered and what they said", async () => {
    const h = show("answered");
    expect(screen.getByText("Waiting for approval")).toBeTruthy();
    expect(on(h.el)).toBe(2);
    const first = thread.answers[0];
    await waitFor(() => expect(h.el.textContent).toContain(first.text));
    expect(h.el.textContent).toContain(`${first.author.name} answered`);
  });

  it("an approved question fills all four bars and shows the approved answer", async () => {
    const h = show("approved");
    expect(h.el.querySelector(".tag")!.textContent).toBe("Approved");
    expect(on(h.el)).toBe(4);
    if (thread.approval) {
      const approved = thread.answers.find((a) => a.id === thread.approval!.answer_id)!;
      await waitFor(() => expect(h.el.textContent).toContain(approved.text));
    }
  });

  it("names you as 'You' when you answered", async () => {
    const me = thread.answers[0].author.id;
    const h = show("answered", { ...thread, approval: null }, me);
    await waitFor(() => expect(h.el.textContent).toContain("You answered"));
  });

  it("tapping opens the tracker for the post", async () => {
    const h = show("open");
    await fireEvent.click(h.el.querySelector("button.track")!);
    expect(h.onOpen).toHaveBeenCalledWith(thread.id);
  });

  it("a failed read shows no reply", async () => {
    const api = { post: vi.fn(async () => { throw new Error("x"); }) };
    const r = render(TrackCard, { props: { api, postId: 1, question: "q", status: "answered", onOpen: vi.fn() } });
    await waitFor(() => expect(api.post).toHaveBeenCalled());
    expect(r.container.textContent).toContain("You'll see the answer here");
  });

  it("an answer a lead edited while approving says so", async () => {
    const lead = { id: "5120", name: "Dana M.", role: "lead" as const };
    const edited = { ...thread, answers: [{ ...thread.answers[0], edited_by: lead, edited_at: "2026-12-04T10:00:00+00:00" }, ...thread.answers.slice(1)] };
    const h = show("approved", edited);
    await waitFor(() => expect(h.el.textContent).toContain("Edited by Dana M. when approving"));
  });

  it("an unedited answer has no edit marker", async () => {
    const h = show("approved");
    await waitFor(() => expect(h.el.textContent).toContain(thread.answers[0].text));
    expect(h.el.textContent).not.toContain("Edited by");
  });
});
