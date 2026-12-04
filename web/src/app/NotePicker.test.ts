import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import NotePicker from "./NotePicker.svelte";
import type { DocSummary } from "../lib/types";

const FIXTURES = import.meta.glob("../../../tests/fixtures/web/*.json", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
const fx = <T>(name: string): T => JSON.parse(FIXTURES[`../../../tests/fixtures/web/${name}.json`]);

afterEach(cleanup);
const DOCS = fx<{ documents: DocSummary[] }>("docs").documents;
const pick = (ids: string[]) => ids.map((id) => DOCS.find((d) => d.doc === id)!);

function show(suggested: DocSummary | null) {
  const h = { onPick: vi.fn(), onSkip: vi.fn() };
  const targets = pick(["front-brake-pads", "brake-fluid-flush", "rear-brake-pads"]);
  const r = render(NotePicker, { props: { question: "Do we flush on every pad job?", targets, suggested, ...h } });
  return { ...r, ...h };
}

describe("NotePicker", () => {
  it("a suggestion is marked Best match, filed with one tap, and the rest stay pickable", async () => {
    const front = pick(["front-brake-pads"])[0];
    const s = show(front);
    expect(screen.getByText("Best match")).toBeTruthy();
    const cards = [...s.container.querySelectorAll("button.card")].map((b) => b.querySelector("b")!.textContent);
    expect(cards).toEqual(pick(["front-brake-pads", "brake-fluid-flush", "rear-brake-pads"]).map((d) => d.title));
    await fireEvent.click(screen.getByRole("button", { name: `File under ${front.title}` }));
    expect(s.onPick).toHaveBeenCalledWith(front);
    await fireEvent.click(s.container.querySelectorAll("button.card")[2]);
    expect(s.onPick.mock.calls[1][0].doc).toBe("rear-brake-pads");
  });

  it("without a suggestion: no Best match and no footer button, just the list", () => {
    const s = show(null);
    expect(screen.queryByText("Best match")).toBeNull();
    expect(screen.queryByRole("button", { name: /^File under/ })).toBeNull();
    expect(s.container.querySelectorAll("button.card").length).toBe(3);
  });

  it("Not now leaves it out of Docs", async () => {
    const s = show(null);
    await fireEvent.click(screen.getByRole("button", { name: "Not now" }));
    expect(s.onSkip).toHaveBeenCalled();
  });
});
