import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/svelte";
import { tick } from "svelte";
import Docs from "./Docs.svelte";
import Shell from "../Shell.svelte";
import { STOPWORDS, citedRanges, contentWords, segments, type DocsView } from "./docs";
import RETRIEVE from "../../../app/retrieve.py?raw";
import { createSession } from "../lib/session";
import type { ShellApi } from "../shell";
import type {
  AskRequest, AskResponse, ContactsResponse, DocDetail, DocSummary, Note, Post, SearchResponse, WebTranscriptionResponse,
} from "../lib/types";

const FIXTURES = import.meta.glob("../../../tests/fixtures/web/*.json", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
const fx = <T>(name: string): T => JSON.parse(FIXTURES[`../../../tests/fixtures/web/${name}.json`]);

afterEach(cleanup);

async function flush() {
  for (let i = 0; i < 12; i++) {
    await Promise.resolve();
    await tick();
  }
}
const text = (el: Element | null) => el?.textContent ?? "";

const DOCS = fx<{ documents: DocSummary[] }>("docs").documents;
const DOC = fx<DocDetail>("doc");
const NOTE = fx<Note>("note");
const SEARCH = fx<SearchResponse>("search");
const PASS = fx<AskResponse>("ask-pass");
const NONE_BOARD = fx<AskResponse>("ask-none-board");
const POST = fx<Post>("post");
const CONTACTS = fx<ContactsResponse>("contacts");

function details(): Record<string, DocDetail> {
  const osha = DOCS.find((d) => !d.synthetic)!;
  return {
    "front-brake-pads": { ...DOC, notes: [NOTE] },
    "shop-safety": {
      doc: "shop-safety", title: "Shop safety", vehicle: "all vehicles", system: "Shop safety", synthetic: true, notes: [],
      sections: [{ chunk_id: "shop-safety#1", type: "hazard", section: "Eyes", body: "Wear eye protection." }],
    },
    [osha.doc]: {
      doc: osha.doc, title: osha.title, vehicle: osha.vehicle, system: osha.system, synthetic: false, notes: [],
      sections: [{ chunk_id: `${osha.doc}#1`, type: "hazard", section: "Bulletin", body: "Real bulletin text." }],
    },
  };
}

function fakeApi(o: { docs?: DocSummary[]; search?: SearchResponse; details?: Record<string, DocDetail>; posts?: Post[]; contacts?: ContactsResponse | Error } = {}) {
  const det = o.details ?? details();
  return {
    docs: vi.fn(async () => ({ documents: o.docs ?? DOCS })),
    doc: vi.fn(async (id: string) => {
      if (!det[id]) throw new Error("no doc");
      return det[id];
    }),
    search: vi.fn(async (_q: string, _v?: string) => o.search ?? SEARCH),
    posts: vi.fn(async () => ({ posts: o.posts ?? [] })),
    contacts: vi.fn(async (_p?: { system?: string; vehicle?: string }) => {
      if (o.contacts instanceof Error) throw o.contacts;
      return o.contacts ?? CONTACTS;
    }),
  };
}

function mountDocs(o: { view?: DocsView; vehicle?: string | null; api?: ReturnType<typeof fakeApi>; tips?: boolean } = {}) {
  const api = o.api ?? fakeApi();
  const session = createSession(null);
  if (o.vehicle !== null) session.setVehicle(o.vehicle ?? "Tarn sedan");
  let view: DocsView = o.view ?? { kind: "home" };
  const onView = vi.fn((v: DocsView) => {
    view = v;
    r.rerender({ api, session, view, onView, onGoAsk, onPostToBoard, onOpenBoard, onRecordTip });
  });
  const onGoAsk = vi.fn();
  const onPostToBoard = vi.fn();
  const onOpenBoard = vi.fn();
  const onRecordTip = o.tips === false ? undefined : vi.fn();
  const r = render(Docs, { props: { api, session, view, onView, onGoAsk, onPostToBoard, onOpenBoard, onRecordTip } });
  return { ...r, api, session, onView, onGoAsk, onPostToBoard, onOpenBoard, onRecordTip, el: r.container };
}

const tileNames = (el: Element) => [...el.querySelectorAll(".st-tile b")].map(text);

describe("Docs home", () => {
  it("shop_safety_tile_always", async () => {
    const h = mountDocs();
    await flush();
    expect(tileNames(h.el)).toEqual(["Brakes", "Fluids & filters", "Electrical", "Shop safety"]);
    expect(text(h.el.querySelector(".st-tile.is-safety"))).toContain("every vehicle");
    // Tarn sedan counts: three brake jobs, as in the mockup.
    expect(text(h.el.querySelectorAll(".st-tile")[0])).toContain("3 jobs");
    await fireEvent.click(screen.getByRole("button", { name: "Larch pickup" }));
    await flush();
    expect(tileNames(h.el)).toContain("Shop safety");
    expect(text(h.el.querySelectorAll(".st-tile")[0])).toContain("2 jobs");
    cleanup();
    // Even before the documents arrive, or when none do, the tile is there.
    const empty = mountDocs({ api: fakeApi({ docs: [] }) });
    await flush();
    expect(tileNames(empty.el)).toEqual(["Shop safety"]);
  });

  it("has a search box and vehicle chips, and a tile opens that system", async () => {
    const h = mountDocs();
    await flush();
    expect(h.el.querySelector(".st-input.is-search")).toBeTruthy();
    expect([...h.el.querySelectorAll(".st-chip")].map(text)).toEqual(["Tarn sedan", "Larch pickup", "All vehicles"]);
    await fireEvent.click(screen.getByText("Brakes"));
    expect(h.onView).toHaveBeenCalledWith({ kind: "system", system: "Brakes" });
  });

  it("a search goes to the search view with the chosen vehicle", async () => {
    const h = mountDocs();
    await flush();
    const box = h.el.querySelector(".st-input.is-search") as HTMLInputElement;
    await fireEvent.input(box, { target: { value: "brake torque" } });
    await fireEvent.submit(box.closest("form")!);
    expect(h.onView).toHaveBeenCalledWith({ kind: "search", q: "brake torque", vehicle: "Tarn sedan" });
  });
});

describe("system list", () => {
  it("lists the jobs with counts and the system's board threads under their own heading", async () => {
    const tip: Post = { ...POST, id: POST.id + 1, kind: "tip", severity: "high", severity_classified: false, question: "Crack the bleeder a quarter turn only.", system: "Brakes" };
    const api = fakeApi({ posts: [{ ...POST, question: "Do we flush brake fluid on every pad job?", system: "Brakes" }, tip] });
    const h = mountDocs({ view: { kind: "system", system: "Brakes" }, api });
    await flush();
    expect(screen.getByText("Front brake pad replacement")).toBeTruthy();
    expect(screen.getByText("6 steps · 2 hazards")).toBeTruthy();
    expect(screen.queryByText("Larch pickup")).toBeNull(); // the Tarn sedan filter
    expect(api.posts).toHaveBeenCalledWith(expect.objectContaining({ system: "Brakes" }));
    const heading = screen.getByText("On the board · Brakes");
    expect(heading.closest(".board-block")).toBeTruthy();
    expect(within(heading.closest(".board-block")!).getByText("Simulated roles")).toBeTruthy();
    expect(within(heading.closest(".board-block")!).getByText("Do we flush brake fluid on every pad job?")).toBeTruthy();
    // A tip's card follows the Board's: Tip and Not rated, no severity tag.
    const tipCard = screen.getByText(tip.question).closest(".st-card")!;
    expect([...tipCard.querySelectorAll(".st-tag")].map((t) => text(t).trim())).toEqual(["Tip", "Not rated", "Open"]);
    expect(tipCard.querySelector(".is-high, .is-level")).toBeNull();
    await fireEvent.click(screen.getByText("Do we flush brake fluid on every pad job?"));
    expect(h.onOpenBoard).toHaveBeenLastCalledWith(POST.id, false);
    await fireEvent.click(screen.getByText(tip.question));
    expect(h.onOpenBoard).toHaveBeenLastCalledWith(tip.id, true);
    await fireEvent.click(screen.getByText("Front brake pad replacement"));
    expect(h.onView).toHaveBeenCalledWith({ kind: "outline", doc: "front-brake-pads" });
  });
});

describe("outline", () => {
  const withTrain = () => details();

  it("background_label: Overview, Step, Hazard and Background labels", async () => {
    mountDocs({ view: { kind: "outline", doc: "front-brake-pads" }, api: fakeApi({ details: withTrain() }) });
    await flush();
    const rows = [...document.querySelectorAll(".toc > *")];
    const label = (i: number) => text(rows[i].querySelector(".st-type"));
    expect(rows.length).toBe(DOC.sections.length);
    expect(label(0)).toBe("Overview");
    expect(label(1)).toBe("Step");
    expect(label(7)).toBe("Hazard");
    expect(rows[7].querySelector(".st-type")!.classList.contains("is-hazard")).toBe(true);
    expect(label(9)).toBe("Background");
    expect(rows[9].querySelector(".st-type")!.classList.contains("is-background")).toBe(true);
    expect(screen.queryByText("Explainer")).toBeNull();
  });

  it("synthetic_banner_everywhere: outline, passage, search and history", async () => {
    const banner = "Synthetic test document · invented values";
    mountDocs({ view: { kind: "outline", doc: "front-brake-pads" } });
    await flush();
    expect(screen.getByText(banner)).toBeTruthy();
    cleanup();
    mountDocs({ view: { kind: "passage", doc: "front-brake-pads", chunk: "front-brake-pads#6" } });
    await flush();
    expect(screen.getByText(banner)).toBeTruthy();
    cleanup();
    // The real OSHA bulletin carries no banner.
    const osha = DOCS.find((d) => !d.synthetic)!;
    mountDocs({ view: { kind: "outline", doc: osha.doc } });
    await flush();
    expect(screen.queryByText(banner)).toBeNull();
    cleanup();
    mountDocs({ view: { kind: "search", q: "torque", vehicle: null } });
    await flush();
    expect(screen.getAllByText("Invented test value").length).toBe(SEARCH.results.filter((r) => r.synthetic).length);
  });

  it("notes_separate_with_provenance", async () => {
    mountDocs({ view: { kind: "outline", doc: "front-brake-pads" } });
    await flush();
    const heading = screen.getByText("Added from the board");
    const block = heading.closest(".board-block")!;
    expect(block).toBeTruthy();
    expect(within(block as HTMLElement).getByText(NOTE.text).classList.contains("st-user-text")).toBe(true);
    expect(text(block)).toContain("Chris P.");
    expect(text(block)).toContain("Dana M.");
    expect(text(block)).toContain("Simulated roles");
    // Never in the document's own list, and never styled as document text.
    expect(document.querySelector(".toc")!.textContent).not.toContain(NOTE.text);
    expect(block.closest(".toc")).toBeNull();
    expect(block.querySelector(".st-type")).toBeNull();
  });

  it("shows no board block when the document has no notes", async () => {
    mountDocs({ view: { kind: "outline", doc: "shop-safety" } });
    await flush();
    expect(screen.queryByText("Added from the board")).toBeNull();
  });

  it("a section opens the passage view; equal Ask about this / Post to board buttons", async () => {
    const h = mountDocs({ view: { kind: "outline", doc: "front-brake-pads" } });
    await flush();
    const row = document.querySelectorAll(".toc button")[5];
    await fireEvent.click(row);
    expect(h.onView).toHaveBeenCalledWith({ kind: "passage", doc: "front-brake-pads", chunk: "front-brake-pads#6" });
    cleanup();
    const k = mountDocs({ view: { kind: "outline", doc: "front-brake-pads" } });
    await flush();
    const actions = k.el.querySelector(".st-actions")!;
    expect(actions.classList.contains("is-single")).toBe(false);
    expect([...actions.querySelectorAll("button")].map(text)).toEqual(["Ask about this", "Post to board"]);
  });

  it("Ask about this sets the document's vehicle and job and hands off to Ask", async () => {
    const h = mountDocs({ view: { kind: "outline", doc: "front-brake-pads" }, vehicle: "Larch pickup" });
    await flush();
    await fireEvent.click(screen.getByText("Ask about this"));
    expect(h.session.get().vehicle).toBe("Tarn sedan");
    expect(h.session.get().job).toBe("front-brake-pads");
    expect(h.onGoAsk).toHaveBeenCalled();
  });

  it("ask_about_all_vehicle_doc_keeps_vehicle", async () => {
    const h = mountDocs({ view: { kind: "outline", doc: "shop-safety" }, vehicle: "Larch pickup" });
    await flush();
    await fireEvent.click(screen.getByText("Ask about this"));
    expect(h.session.get().vehicle).toBe("Larch pickup");
    expect(h.session.get().job).toBe("shop-safety");
    expect(h.onGoAsk).toHaveBeenCalled();
  });

  it("Post to board opens Confirm with an empty question for this document", async () => {
    const h = mountDocs({ view: { kind: "outline", doc: "front-brake-pads" } });
    await flush();
    await fireEvent.click(screen.getByText("Post to board"));
    expect(h.onPostToBoard).toHaveBeenCalledWith({ question: "", vehicle: "Tarn sedan", job: "front-brake-pads" });
    cleanup();
    const k = mountDocs({ view: { kind: "outline", doc: "shop-safety" }, vehicle: "Larch pickup" });
    await flush();
    await fireEvent.click(screen.getByText("Post to board"));
    expect(k.onPostToBoard).toHaveBeenCalledWith({ question: "", vehicle: "Larch pickup", job: "shop-safety" });
  });
});

describe("record a tip", () => {
  it("a job outline offers Record a tip for this job with the job and vehicle filter", async () => {
    const h = mountDocs({ view: { kind: "outline", doc: "front-brake-pads" }, vehicle: "Tarn sedan" });
    await flush();
    const tip = screen.getByRole("button", { name: "Record a tip for this job" });
    // its own single action under the paired Ask about this / Post to board row
    expect(tip.closest(".st-actions")!.classList.contains("is-single")).toBe(true);
    await fireEvent.click(tip);
    expect(h.onRecordTip).toHaveBeenCalledWith({ vehicle: "Tarn sedan", job: "front-brake-pads" });
    cleanup();
    // A vehicle-specific job keeps its document's own vehicle, whatever the filter says.
    const k = mountDocs({ view: { kind: "outline", doc: "front-brake-pads" }, vehicle: "Larch pickup" });
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Record a tip for this job" }));
    expect(k.onRecordTip).toHaveBeenCalledWith({ vehicle: "Tarn sedan", job: "front-brake-pads" });
    cleanup();
    // Not offered when the shell gives no hand-off (session mode, or nobody signed in).
    mountDocs({ view: { kind: "outline", doc: "front-brake-pads" }, tips: false });
    await flush();
    expect(screen.getByRole("button", { name: "Post to board" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Record a tip for this job" })).toBeNull();
  });

  it("an all-vehicles job's tip carries no vehicle", async () => {
    const h = mountDocs({ view: { kind: "outline", doc: "shop-safety" }, vehicle: "Larch pickup" });
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Record a tip for this job" }));
    expect(h.onRecordTip).toHaveBeenCalledWith({ vehicle: null, job: "shop-safety" });
  });
});

describe("citations", () => {
  const body = PASS.sources[0].section_body;
  const cite = PASS.citations[0];
  const off = PASS.sources[0].citation_offset;

  it("citation_highlight_maps_offset", () => {
    expect(off).toBe(70);
    const r = citedRanges(body, [cite], "front-brake-pads#6", off);
    expect(r.length).toBe(1);
    expect(body.slice(r[0][0], r[0][1])).toBe(cite.cited_text);
    expect(r[0][0]).toBe(cite.start_char_index - off);
  });

  it("falls back to searching for the quoted text when the offset is off", () => {
    const r = citedRanges(body, [cite], "front-brake-pads#6", off + 9);
    expect(r.length).toBe(1);
    expect(body.slice(r[0][0], r[0][1])).toBe(cite.cited_text);
  });

  it("never highlights a wrong span: unverifiable text gives no range", () => {
    expect(citedRanges(body, [{ ...cite, cited_text: "Tighten to 99 ft-lb." }], "front-brake-pads#6", off)).toEqual([]);
    expect(citedRanges(body, [{ ...cite, cited_text: "" }], "front-brake-pads#6", off)).toEqual([]);
    // another chunk's citation is ignored
    expect(citedRanges(body, [{ ...cite, source_id: "other#1" }], "front-brake-pads#6", off)).toEqual([]);
  });

  it("overlapping and nested citations never change the passage text", () => {
    // Codex frontend review P0: four valid spans kept [52, 97] and [95, 97] and rendered
    // "7979 ft-lb" for the synthetic 79 ft-lb.
    const at = (text: string) => {
      const s = body.indexOf(text);
      expect(s).toBeGreaterThanOrEqual(0);
      return { ...cite, start_char_index: s + off, end_char_index: s + off + text.length, cited_text: text };
    };
    const sentence = "Tighten the front caliper bracket bolts to 79 ft-lb.";
    const spans = [
      at(sentence),
      at("bracket bolts"),
      at("79 ft-lb"),
      at("79 ft-lb. Tighten the front slide pin"),
      at("lb."),
    ];
    for (const order of [spans, [...spans].reverse()]) {
      const r = citedRanges(body, order, "front-brake-pads#6", off);
      expect(segments(body, r).map((x) => x.text).join("")).toBe(body);
      r.forEach((x, i) => i > 0 && expect(x[0]).toBeGreaterThanOrEqual(r[i - 1][1]));
      // The union is marked: the whole sentence and the overlap past it.
      const marked = segments(body, r).filter((x) => x.marked).map((x) => x.text).join("|");
      expect(marked).toContain(sentence);
      expect(marked).toContain("Tighten the front slide pin");
    }
  });

  it("the passage view marks exactly the cited span", async () => {
    mountDocs({
      view: { kind: "passage", doc: "front-brake-pads", chunk: "front-brake-pads#6", highlight: { offset: off, citations: PASS.citations } },
    });
    await flush();
    const marks = [...document.querySelectorAll("mark")];
    expect(marks.map(text)).toEqual([cite.cited_text]);
    expect(text(document.querySelector(".passage-body"))).toBe(body);
  });

  it("passage_shows_neighbours: the whole document, the cited section marked and focused", async () => {
    // Codex frontend review P1 #9: a source link once opened a single section, without its neighbours.
    mountDocs({
      view: { kind: "passage", doc: "front-brake-pads", chunk: "front-brake-pads#6", highlight: { offset: off, citations: PASS.citations } },
    });
    await flush();
    const sec = (id: string) => document.querySelector(`[data-chunk="${id}"]`);
    expect([...document.querySelectorAll("[data-chunk]")].map((e) => e.getAttribute("data-chunk"))).toEqual(DOC.sections.map((s) => s.chunk_id));
    expect(sec("front-brake-pads#5")).toBeTruthy();
    expect(sec("front-brake-pads#7")).toBeTruthy();
    expect(text(sec("front-brake-pads#5"))).toContain(DOC.sections[4].body);
    expect(text(sec("front-brake-pads#7"))).toContain(DOC.sections[6].body);
    const marks = [...document.querySelectorAll("mark")];
    expect(marks.length).toBe(1);
    expect(sec("front-brake-pads#6")!.contains(marks[0])).toBe(true);
    expect(document.activeElement).toBe(sec("front-brake-pads#6"));
    // A citation of the cited chunk never marks a neighbour, even one whose text repeats it.
    expect(sec("front-brake-pads#5")!.querySelector("mark")).toBeNull();
  });

  it("no highlight when none was requested", async () => {
    mountDocs({ view: { kind: "passage", doc: "front-brake-pads", chunk: "front-brake-pads#6" } });
    await flush();
    expect(document.querySelector("mark")).toBeNull();
    expect(text(document.querySelector(".passage-body"))).toBe(body);
  });
});

describe("search", () => {
  it("search_related_fallback: says so, then lists the related sections", async () => {
    const api = fakeApi({ search: { results: [], related: SEARCH.related, nothing_matched: false, searched_for: [] } });
    mountDocs({ view: { kind: "search", q: "rear wheel bearing nut torque", vehicle: "Tarn sedan" }, api });
    await flush();
    expect(api.search).toHaveBeenCalledWith("rear wheel bearing nut torque", "Tarn sedan");
    const msg = screen.getByText("No section matches all search terms");
    const first = document.querySelector(".hit")!;
    expect(msg.compareDocumentPosition(first) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(document.querySelectorAll(".hit").length).toBe(SEARCH.related.length);
  });

  it("matches show with no fallback message; a hit opens its passage", async () => {
    const h = mountDocs({ view: { kind: "search", q: "torque", vehicle: null } });
    await flush();
    expect(screen.queryByText("No section matches all search terms")).toBeNull();
    expect(document.querySelectorAll(".hit").length).toBe(SEARCH.results.length);
    await fireEvent.click(document.querySelector(".hit")!);
    expect(h.onView).toHaveBeenCalledWith(expect.objectContaining({ kind: "passage", chunk: SEARCH.results[0].chunk_id, doc: SEARCH.results[0].doc }));
  });

  it("search says what a crew word was searched as", async () => {
    const api = fakeApi({
      search: { ...SEARCH, searched_for: [{ term: "juice", means: ["fluid"] }, { term: "rotor", means: ["disc", "disk"] }] },
    });
    mountDocs({ view: { kind: "search", q: "brake juice rotor", vehicle: null }, api });
    await flush();
    const lines = [...document.querySelectorAll(".searched-for")].map((e) => text(e));
    expect(lines).toEqual(['Searched for "juice" as: fluid', 'Searched for "rotor" as: disc, disk']);
    const first = document.querySelector(".hit")!;
    expect(document.querySelector(".searched-for")!.compareDocumentPosition(first) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("no line when nothing was expanded", async () => {
    const api = fakeApi({ search: { ...SEARCH, searched_for: [] } });
    mountDocs({ view: { kind: "search", q: "torque", vehicle: null }, api });
    await flush();
    expect(document.querySelector(".hit")).toBeTruthy();
    expect(document.querySelector(".searched-for")).toBeNull();
    expect(screen.queryByText(/Searched for/)).toBeNull();
  });

  it("nothing at all says so plainly", async () => {
    const api = fakeApi({ search: { results: [], related: [], nothing_matched: true, searched_for: [] } });
    mountDocs({ view: { kind: "search", q: "zzz", vehicle: null }, api });
    await flush();
    expect(screen.getByText("No section matches all search terms")).toBeTruthy();
    expect(document.querySelectorAll(".hit").length).toBe(0);
  });
});

describe("content words", () => {
  it("uses exactly the backend's stopword list (app/retrieve.py)", () => {
    const block = /STOPWORDS = frozenset\(\s*"""([\s\S]*?)"""/.exec(RETRIEVE)![1];
    expect([...STOPWORDS].sort()).toEqual([...new Set(block.split(/\s+/).filter(Boolean))].sort());
  });

  it("drops question filler and keeps the part words", () => {
    expect(contentWords("how tight do the front caliper bracket bolts go")).toBe("tight front caliper bracket bolts");
    expect(contentWords("rear wheel bearing nut torque")).toBe("rear wheel bearing nut torque");
    expect(contentWords("What's the torque?")).toBe("torque");
  });
});

// --- through the shell: Ask hand-offs ------------------------------------------------------

function shellApi() {
  const d = fakeApi();
  const asks: { req: AskRequest; resolve: (r: AskResponse) => void }[] = [];
  const api = {
    ...d,
    mode: vi.fn(async () => ({ mode: "team" as const })),
    script: vi.fn(async () => fx("script")),
    vehicles: vi.fn(async () => fx<{ vehicles: string[] }>("vehicles")),
    vocabulary: vi.fn(async () => fx<{ parts: string[] }>("vocabulary")),
    signin: vi.fn(async () => fx("signin")),
    signout: vi.fn(),
    roster: vi.fn(async () => fx("roster")),
    createPost: vi.fn(),
    post: vi.fn(async () => fx("thread")),
    answer: vi.fn(), vote: vi.fn(), approve: vi.fn(), addNote: vi.fn(), removeNote: vi.fn(),
    transcribe: vi.fn(async (): Promise<WebTranscriptionResponse> => ({ request_id: "t", heard: "", no_speech: true, timings_ms: {} })),
    cancel: vi.fn(async (id: string) => ({ request_id: id, cancelled: false })),
    ask: vi.fn((req: AskRequest) => new Promise<AskResponse>((resolve) => asks.push({ req, resolve }))),
  };
  return { api, asks };
}

async function shellMount(vehicle = "Tarn sedan") {
  const f = shellApi();
  const session = createSession(null);
  session.setVehicle(vehicle);
  let n = 0;
  const recorder = { start: vi.fn(async () => {}), stop: vi.fn(async () => new Blob()), discard: vi.fn() };
  const r = render(Shell, { props: { api: f.api as unknown as ShellApi, recorder, session, now: () => 0, uuid: () => `u-${++n}` } });
  await flush();
  return { ...f, session, el: r.container };
}

async function typeAsk(h: Awaited<ReturnType<typeof shellMount>>, q: string, answer: AskResponse) {
  await fireEvent.click(screen.getByText("Type"));
  await flush();
  await fireEvent.input(screen.getByLabelText("Question"), { target: { value: q } });
  await fireEvent.click(screen.getByLabelText("Send"));
  await flush();
  h.asks[0].resolve(answer);
  await flush();
}

describe("Ask hand-offs", () => {
  it("source link opens the passage view for that chunk with the citation highlighted", async () => {
    const h = await shellMount();
    await typeAsk(h, "front caliper bolts", PASS);
    await fireEvent.click(document.querySelector(".st-source button.link")!);
    await flush();
    expect(screen.getByRole("tab", { name: /Docs/ }).getAttribute("aria-selected")).toBe("true");
    expect(h.api.doc).toHaveBeenCalledWith("front-brake-pads");
    expect([...document.querySelectorAll("mark")].map(text)).toEqual([PASS.citations[0].cited_text]);
  });

  it("Browse docs from a NONE answer opens search prefilled with content words, filtered to the vehicle", async () => {
    const h = await shellMount("Larch pickup");
    await typeAsk(h, "what is the rear wheel bearing nut torque", { ...NONE_BOARD, board: null, vehicle: "Larch pickup" });
    await fireEvent.click(screen.getByText("Browse docs"));
    await flush();
    expect(screen.getByRole("tab", { name: /Docs/ }).getAttribute("aria-selected")).toBe("true");
    expect(h.api.search).toHaveBeenCalledWith("rear wheel bearing nut torque", "Larch pickup");
    expect((document.querySelector(".st-input.is-search") as HTMLInputElement).value).toBe("rear wheel bearing nut torque");
  });

  it("Ask about this switches to the Ask tab", async () => {
    const h = await shellMount();
    await fireEvent.click(screen.getByRole("tab", { name: /Docs/ }));
    await flush();
    await fireEvent.click(screen.getByText("Brakes"));
    await flush();
    await fireEvent.click(screen.getByText("Front brake pad replacement"));
    await flush();
    await fireEvent.click(screen.getByText("Ask about this"));
    await flush();
    expect(screen.getByRole("tab", { name: /Ask/ }).getAttribute("aria-selected")).toBe("true");
    expect(h.session.get().job).toBe("front-brake-pads");
  });

  it("Post to board from an outline opens Confirm with an empty question", async () => {
    await shellMount();
    await fireEvent.click(screen.getByRole("tab", { name: /Docs/ }));
    await flush();
    await fireEvent.click(screen.getByText("Brakes"));
    await flush();
    await fireEvent.click(screen.getByText("Front brake pad replacement"));
    await flush();
    await fireEvent.click(screen.getByText("Post to board"));
    await flush();
    expect(screen.getByRole("tab", { name: /Board/ }).getAttribute("aria-selected")).toBe("true");
    // Not signed in yet: the board asks who you are first, and the draft waits behind it.
    expect(document.body.textContent).toMatch(/Who are you|Sign in|ID/i);
  });
});

describe("contacts", () => {
  it("the Contacts row opens the directory, grouped by kind, labelled Synthetic contacts, with no tel: link", async () => {
    const h = mountDocs();
    await flush();
    expect(tileNames(h.el)).toEqual(["Brakes", "Fluids & filters", "Electrical", "Shop safety"]);
    const row = screen.getByRole("button", { name: /Contacts · who to call/ });
    expect(text(row)).toContain("Synthetic contacts");
    await fireEvent.click(row);
    expect(h.onView).toHaveBeenCalledWith({ kind: "contacts" });
    await flush();
    expect(screen.getByRole("heading", { name: "Contacts" })).toBeTruthy();
    expect(screen.getByText("Synthetic contacts")).toBeTruthy();
    for (const c of CONTACTS.contacts) {
      expect(screen.getByText(c.name)).toBeTruthy();
      expect(screen.getByText(c.phone)).toBeTruthy();
      expect(screen.getByText(c.note)).toBeTruthy();
    }
    expect(screen.getAllByText("Kept by Jordan R.").length).toBe(2);
    const groups = [...h.el.querySelectorAll(".group")].map(text);
    expect(groups).toEqual(CONTACTS.contacts.map((c) => c.kind));
    expect(h.el.querySelector('a[href^="tel:"]')).toBeNull();
    expect(h.el.querySelector("a")).toBeNull();
  });

  it("the Docs vehicle filter scopes the directory", async () => {
    const h = mountDocs({ view: { kind: "contacts" } });
    await flush();
    expect(h.api.contacts).toHaveBeenLastCalledWith({ vehicle: "Tarn sedan" });
    await fireEvent.click(screen.getByRole("button", { name: "Larch pickup" }));
    await flush();
    expect(h.api.contacts).toHaveBeenLastCalledWith({ vehicle: "Larch pickup" });
    await fireEvent.click(screen.getByRole("button", { name: "All vehicles" }));
    await flush();
    expect(h.api.contacts).toHaveBeenLastCalledWith({});
  });

  it("a system page lists who to call for its system and the current vehicle filter", async () => {
    const rows = CONTACTS.contacts.filter((c) => c.systems.includes("Brakes"));
    const api = fakeApi({ contacts: { contacts: rows, synthetic: true } });
    mountDocs({ view: { kind: "system", system: "Brakes" }, api });
    await flush();
    expect(api.contacts).toHaveBeenCalledWith({ system: "Brakes", vehicle: "Tarn sedan" });
    const block = screen.getByRole("region", { name: "Who to call" });
    expect(within(block).getByRole("heading", { name: "Who to call" })).toBeTruthy();
    expect(within(block).getByText("Synthetic contacts")).toBeTruthy();
    for (const c of rows) expect(within(block).getByText(c.name)).toBeTruthy();
    expect(within(block).getAllByText(/^Kept by /).length).toBe(rows.length);
    cleanup();
    const none = fakeApi({ contacts: { contacts: [], synthetic: true } });
    mountDocs({ view: { kind: "system", system: "Brakes" }, api: none });
    await flush();
    expect(screen.queryByText("Who to call")).toBeNull();
    expect(screen.queryByText("Synthetic contacts")).toBeNull();
  });

  it("a system page with All vehicles sends no vehicle", async () => {
    const api = fakeApi();
    mountDocs({ view: { kind: "system", system: "Brakes" }, api, vehicle: null });
    await flush();
    expect(api.contacts).toHaveBeenCalledWith({ system: "Brakes" });
  });

  it("a failed directory load shows the outage pattern inside the view only", async () => {
    const api = fakeApi({ contacts: new Error("down") });
    const h = mountDocs({ view: { kind: "contacts" }, api });
    await flush();
    expect(screen.getByText("Couldn't load the contacts.")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Contacts" })).toBeTruthy();
    expect(screen.getByRole("button", { name: /Docs/ })).toBeTruthy();
    expect(screen.queryByText("Couldn't load the documents.")).toBeNull();
    expect(h.el.querySelector(".group")).toBeNull();
  });
});
