import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import DocsSheet from "./DocsSheet.svelte";
import type { DocsUi } from "./flow";
import type { DocSummary, SearchHit, SearchResponse } from "../lib/types";

const FIXTURES = import.meta.glob("../../../tests/fixtures/web/*.json", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
const fx = <T>(name: string): T => JSON.parse(FIXTURES[`../../../tests/fixtures/web/${name}.json`]);

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

const DOCS = fx<{ documents: DocSummary[] }>("docs").documents;
const SEARCH = fx<SearchResponse>("search");

function show(search: SearchResponse, q: string) {
  vi.useFakeTimers();
  const ui: DocsUi = { q, vehicle: "All", system: "All", sort: "az" };
  const api = { search: vi.fn(async () => search), docHistory: vi.fn(async (doc: string) => ({ doc, versions: [] })) };
  const r = render(DocsSheet, { props: { api, docs: DOCS, ui, onOpen: vi.fn(), onBack: vi.fn() } });
  return { ...r, api };
}
const cards = (el: Element) => [...el.querySelectorAll("button.card")];

describe("DocsSheet search", () => {
  it("a passage match from the server lists its document with the section", async () => {
    const hit: SearchHit = SEARCH.results[0] ?? SEARCH.related[0];
    const r = show({ ...SEARCH, results: [hit], related: [], nothing_matched: false }, "zzqq");
    await vi.advanceTimersByTimeAsync(250);
    expect(r.api.search).toHaveBeenCalledWith("zzqq");
    expect(cards(r.container).length).toBe(1);
    expect(r.container.querySelector(".hit")!.textContent).toContain(hit.section);
  });

  it("the server's related fallback is not a match: nothing matched says so", async () => {
    const hit: SearchHit = SEARCH.results[0] ?? SEARCH.related[0];
    const r = show({ ...SEARCH, results: [], related: [hit], nothing_matched: true }, "zzqq");
    await vi.advanceTimersByTimeAsync(250);
    expect(cards(r.container).length).toBe(0);
    expect(screen.getByText("No docs match")).toBeTruthy();
  });

  it("Clear empties the search and the filters", async () => {
    const r = show({ ...SEARCH, results: [], related: [], nothing_matched: true }, "zzqq");
    await vi.advanceTimersByTimeAsync(250);
    await fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    expect((screen.getByRole("searchbox", { name: "Search docs" }) as HTMLInputElement).value).toBe("");
    expect(cards(r.container).length).toBe(DOCS.length);
  });
});
