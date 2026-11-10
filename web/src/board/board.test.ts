import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/svelte";
import { tick } from "svelte";
import SignIn from "./SignIn.svelte";
import ConfirmPost from "./ConfirmPost.svelte";
import Posted from "./Posted.svelte";
import BoardFeed from "./BoardFeed.svelte";
import ThreadView from "./ThreadView.svelte";
import NoteDialog from "./NoteDialog.svelte";
import Shell from "../Shell.svelte";
import { SEEN_KEY, markSeen, memoryKeeper, noteTargets, readSeen, sameAsAsked, sortAnswers, unseenCount, type TipKeeper } from "./board";
import { ApiError, createApi } from "../lib/api";
import { createSession, EMPLOYEE_KEY } from "../lib/session";
import type {
  Answer, ApproveResponse, AskRequest, AskResponse, DocDetail, DocSummary, SearchResponse, Employee, Note, NoteRequest, Post, PostRequest, RosterResponse,
  ScriptResponse, Thread, TipRequest,
  WebTranscriptionResponse,
} from "../lib/types";

const FIXTURES = import.meta.glob("../../../tests/fixtures/web/*.json", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
const fx = <T>(name: string): T => JSON.parse(FIXTURES[`../../../tests/fixtures/web/${name}.json`]);

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

interface Deferred<T> {
  promise: Promise<T>;
  resolve: (v: T) => void;
  reject: (e: unknown) => void;
}
function deferred<T>(): Deferred<T> {
  let resolve!: (v: T) => void;
  let reject!: (e: unknown) => void;
  const promise = new Promise<T>((a, b) => ((resolve = a), (reject = b)));
  return { promise, resolve, reject };
}
async function flush() {
  for (let i = 0; i < 12; i++) {
    await Promise.resolve();
    await tick();
  }
}
const text = (el: Element | null) => el?.textContent ?? "";

function memStorage(): Storage {
  const m = new Map<string, string>();
  return {
    getItem: (k: string) => m.get(k) ?? null,
    setItem: (k: string, v: string) => void m.set(k, String(v)),
    removeItem: (k: string) => void m.delete(k),
    clear: () => m.clear(),
    key: (i: number) => [...m.keys()][i] ?? null,
    get length() {
      return m.size;
    },
  } as Storage;
}

const JORDAN = fx<Employee>("signin"); // 4417, technician
const DANA: Employee = { id: "5120", name: "Dana M.", role: "lead", bay: "Bay 1" };
const DOCS = fx<{ documents: DocSummary[] }>("docs").documents;
const SCRIPT = fx<ScriptResponse>("script");
const THREAD = fx<Thread>("thread");
const POST = fx<Post>("post");
const TIP = fx<Post>("tip");
const NOTE = fx<Note>("note");
const NOW = Date.parse("2026-11-10T05:15:00+00:00");
const ROSTER = fx<RosterResponse>("roster");
const BUSY_LINE = "Busy, try again in a moment.";

const fakeRecorder = () => ({
  /** Each start's 30 s limit callback, so a test can fire it. */
  limits: [] as (() => void)[],
  start: vi.fn(async function (this: { limits: (() => void)[] }, onLimit: () => void) {
    this.limits.push(onLimit);
  }),
  stop: vi.fn(async () => new Blob(["RIFF"], { type: "audio/wav" })),
  discard: vi.fn(),
});
const heard = (t: string): WebTranscriptionResponse => ({ request_id: "t", heard: t, no_speech: false, timings_ms: {} });

function fakeApi(o: { mode?: "team" | "session"; thread?: Thread; posts?: Post[] } = {}) {
  const creates: { req: PostRequest; d: Deferred<Post> }[] = [];
  const tips: { req: TipRequest; d: Deferred<Post> }[] = [];
  const transcribes: Deferred<WebTranscriptionResponse>[] = [];
  const asks: { req: AskRequest; d: Deferred<AskResponse> }[] = [];
  let thread = o.thread ?? THREAD;
  const api = {
    mode: vi.fn(async () => ({ mode: o.mode ?? "team" })),
    script: vi.fn(async () => SCRIPT),
    vehicles: vi.fn(async () => fx<{ vehicles: string[] }>("vehicles")),
    vocabulary: vi.fn(async () => fx<{ parts: string[] }>("vocabulary")),
    docs: vi.fn(async () => ({ documents: DOCS })),
    doc: vi.fn(async (_id: string) => fx<DocDetail>("doc")),
    search: vi.fn(async (_q: string, _v?: string) => fx<SearchResponse>("search")),
    signin: vi.fn(async (id: string) => {
      if (id === JORDAN.id) return JORDAN;
      if (id === DANA.id) return DANA;
      throw new ApiError("unauthorized", "That ID is not on the roster.", 401);
    }),
    signout: vi.fn(),
    setEmployee: vi.fn(),
    roster: vi.fn(async () => ROSTER),
    createPost: vi.fn((req: PostRequest) => {
      const d = deferred<Post>();
      creates.push({ req, d });
      return d.promise;
    }),
    createTip: vi.fn((req: TipRequest) => {
      const d = deferred<Post>();
      tips.push({ req, d });
      return d.promise;
    }),
    posts: vi.fn(async () => ({ posts: o.posts ?? [POST] })),
    contacts: vi.fn(async () => ({ contacts: [], synthetic: true as const })),
    post: vi.fn(async (_id: number) => thread),
    answer: vi.fn(async (_id: number, t: string): Promise<Answer> => ({ ...fx<Answer>("answer"), id: 99, text: t })),
    vote: vi.fn(async (id: number) => ({ answer_id: id, votes: 7 })),
    approve: vi.fn(async (id: number): Promise<ApproveResponse> => ({ ...fx<ApproveResponse>("approve"), answer_id: id })),
    addNote: vi.fn(async (_id: number, _b: NoteRequest) => NOTE),
    removeNote: vi.fn(async (id: number) => ({ note_id: id, removed: true as const })),
    transcribe: vi.fn((_id: string, _wav: Blob) => {
      const d = deferred<WebTranscriptionResponse>();
      transcribes.push(d);
      return d.promise;
    }),
    cancel: vi.fn(async (id: string) => ({ request_id: id, cancelled: false })),
    ask: vi.fn((req: AskRequest) => {
      const d = deferred<AskResponse>();
      asks.push({ req, d });
      return d.promise;
    }),
  };
  return { api, creates, tips, transcribes, asks, setThread: (t: Thread) => (thread = t) };
}
type Fake = ReturnType<typeof fakeApi>;

/** Hold the mic past 300 ms and release it. */
async function hold(name: RegExp | string, clock: { t: number }) {
  const mic = screen.getByRole("button", { name });
  await fireEvent.pointerDown(mic);
  await flush();
  clock.t += 800;
  await fireEvent.pointerUp(mic);
  await fireEvent.lostPointerCapture(mic);
  await flush();
}

// --- confirm ----------------------------------------------------------------------------

function confirm(f: Fake, o: { pilot?: "team" | "session"; question?: string; clock?: { t: number } } = {}) {
  let n = 0;
  const clock = o.clock ?? { t: 0 };
  const handlers = { onCancel: vi.fn(), onPosted: vi.fn(), onSignedOut: vi.fn() };
  const recorder = fakeRecorder();
  const r = render(ConfirmPost, {
    props: {
      api: f.api, recorder, employee: JORDAN, docs: DOCS,
      draft: { question: o.question ?? "rear wheel bearing nut torque", vehicle: "Tarn sedan", job: "front-brake-pads" },
      pilot: o.pilot ?? "team", lines: SCRIPT.board_questions,
      uuid: () => `key-${++n}`, now: () => clock.t, ...handlers,
    },
  });
  return { ...r, ...handlers, clock, recorder, el: r.container };
}
const question = () => screen.getByRole("textbox", { name: "Your question" }) as HTMLTextAreaElement;
const postButton = () => screen.getByRole("button", { name: "Post" }) as HTMLButtonElement;

describe("confirm", () => {
  it("confirm_has_no_anonymous_severity_or_search_claim", async () => {
    const c = confirm(fakeApi());
    await flush();
    expect(question().value).toBe("rear wheel bearing nut torque"); // exactly as heard, no rewrite
    const body = text(c.el);
    expect(body).not.toMatch(/anonymous/i);
    expect(body).not.toMatch(/severity|\bhigh\b|\bmedium\b|\blow\b/i);
    expect(body).not.toMatch(/already checked|searched|no match|tidied/i);
    expect(c.el.querySelector(".st-tag")).toBeNull();
    expect(c.el.querySelectorAll('input[type="checkbox"]').length).toBe(0);
    expect(body).toContain("Posting as");
    expect(body).toContain("Jordan R.");
    expect(body).toContain("ID 4417");
    // vehicle and job tags are removable; the job shows by its document title
    expect(screen.getByRole("button", { name: "Remove Tarn sedan" })).toBeTruthy();
    await fireEvent.click(screen.getByRole("button", { name: "Remove Front brake pad replacement" }));
    expect(screen.queryByRole("button", { name: "Remove Front brake pad replacement" })).toBeNull();
    // Cancel and Post share one paired row
    const row = postButton().closest(".st-actions")!;
    expect([...row.querySelectorAll("button")].map((b) => text(b).trim())).toEqual(["Cancel", "Post"]);
  });

  it("post_disabled_in_flight_and_key_per_revision", async () => {
    const f = fakeApi();
    const c = confirm(f);
    await flush();
    await fireEvent.click(postButton());
    await flush();
    expect(f.creates.length).toBe(1);
    expect(postButton().disabled).toBe(true);
    await fireEvent.click(postButton());
    expect(f.creates.length).toBe(1);
    const first = f.creates[0].req;
    expect(first).toEqual({ question: "rear wheel bearing nut torque", vehicle: "Tarn sedan", job: "front-brake-pads", idempotency_key: "key-1" });
    expect("severity" in first).toBe(false);
    // a failure keeps the draft; re-posting the same revision reuses its key
    f.creates[0].d.reject(new ApiError("internal_error", "Could not reach the ShopTalk backend.", 0));
    await flush();
    expect(postButton().disabled).toBe(false);
    expect(question().value).toBe("rear wheel bearing nut torque");
    await fireEvent.click(postButton());
    await flush();
    expect(f.creates[1].req.idempotency_key).toBe("key-1");
    f.creates[1].d.reject(new ApiError("internal_error", "x", 500));
    await flush();
    // an edit is a new revision, and so is removing a tag
    await fireEvent.input(question(), { target: { value: "rear wheel bearing nut torque on the Tarn" } });
    await fireEvent.click(postButton());
    await flush();
    expect(f.creates[2].req.idempotency_key).toBe("key-2");
    f.creates[2].d.reject(new ApiError("internal_error", "x", 500));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Remove Tarn sedan" }));
    await fireEvent.click(postButton());
    await flush();
    expect(f.creates[3].req).toMatchObject({ vehicle: null, idempotency_key: "key-3" });
    f.creates[3].d.resolve(POST);
    await flush();
    expect(c.onPosted).toHaveBeenCalledWith(POST);
  });

  it("a busy service says so plainly and keeps the draft", async () => {
    const f = fakeApi();
    const c = confirm(f);
    await flush();
    await fireEvent.click(postButton());
    f.creates[0].d.reject(new ApiError("busy", "busy", 409));
    await flush();
    expect(text(c.el)).toContain(BUSY_LINE);
    expect(c.el.querySelector(".is-outage")).toBeNull();
    expect(question().value).toBe("rear wheel bearing nut torque");
    expect(postButton().disabled).toBe(false);
  });

  it("session mode sends the canonical board line, and offers the lines when off-script", async () => {
    const f = fakeApi({ mode: "session" });
    const c = confirm(f, { pilot: "session", question: "what's the torque on the rear wheel bearing nut" });
    await flush();
    await fireEvent.click(postButton());
    await flush();
    expect(f.creates[0].req.question).toBe("What's the torque on the rear wheel bearing nut?");
    f.creates[0].d.reject(new ApiError("internal_error", "x", 500));
    await flush();
    await fireEvent.input(question(), { target: { value: "how do I fix the radio" } });
    await fireEvent.click(postButton());
    await flush();
    expect(f.creates.length).toBe(1);
    expect(text(c.el)).toContain("That wasn't one of the scripted lines.");
    const lines = screen.getByRole("group", { name: "Scripted lines" });
    await fireEvent.click(within(lines).getByRole("button", { name: "what's the torque for the spark plugs" }));
    expect(question().value).toBe("what's the torque for the spark plugs");
  });

  it("session mode: an approved variant whose key differs from its line posts the canonical line, typed or said", async () => {
    const lines = [{ id: "b-x", text: "It isn't on the lift sheet.", variants: ["It's not on the lift sheet."] }];
    const f = fakeApi({ mode: "session" });
    const clock = { t: 0 };
    render(ConfirmPost, {
      props: {
        api: f.api, recorder: fakeRecorder(), employee: JORDAN, docs: DOCS, pilot: "session", lines, now: () => clock.t,
        draft: { question: "it's not on the lift sheet", vehicle: null, job: null }, onCancel: vi.fn(), onPosted: vi.fn(),
      },
    });
    await flush();
    await fireEvent.click(postButton());
    await flush();
    expect(f.creates[0].req.question).toBe("It isn't on the lift sheet.");
    f.creates[0].d.reject(new ApiError("internal_error", "x", 500));
    await flush();
    await hold("Hold to re-say", clock);
    f.transcribes[0].resolve(heard("It's not on the lift sheet."));
    await flush();
    expect(question().value).toBe("It isn't on the lift sheet.");
  });

  it("a server not_in_script refusal shows the same message", async () => {
    const f = fakeApi({ mode: "session" });
    const c = confirm(f, { pilot: "session", question: "What's the torque on the rear wheel bearing nut?" });
    await flush();
    await fireEvent.click(postButton());
    f.creates[0].d.reject(new ApiError("invalid_input", "Say or choose a scripted line.", 422, "not_in_script"));
    await flush();
    expect(text(c.el)).toContain("That wasn't one of the scripted lines.");
  });

  it("re-say transcribes only and replaces the question with what was heard", async () => {
    const f = fakeApi();
    const c = confirm(f);
    await flush();
    await hold("Hold to re-say", c.clock);
    expect(f.transcribes.length).toBe(1);
    f.transcribes[0].resolve(heard("rear wheel bearing nut torque on the Larch"));
    await flush();
    expect(question().value).toBe("rear wheel bearing nut torque on the Larch");
    expect(f.api.ask).not.toHaveBeenCalled();
  });
});

// --- board voice interruptions ---------------------------------------------------------------

/** The page goes hidden (another browser tab), as AskScreen's own test does. */
async function hidePage() {
  const vis = vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
  document.dispatchEvent(new Event("visibilitychange"));
  await flush();
  vis.mockRestore();
}

describe("board voice interruptions", () => {
  const voiced = [
    ["Confirm's Re-say", (f: Fake) => confirm(f), "Hold to re-say"],
    ["the thread composer", (f: Fake) => threadView(f), "Hold to say your answer"],
  ] as const;

  for (const [where, mount, mic] of voiced) {
    it(`${where}: a tap-latched recording is cancelled when the page is hidden; nothing is transcribed`, async () => {
      const f = fakeApi();
      const v = mount(f);
      await flush();
      const button = screen.getByRole("button", { name: mic });
      await fireEvent.pointerDown(button);
      await flush();
      v.clock.t += 100; // a tap: the mic stays open until the next press
      await fireEvent.pointerUp(button);
      await fireEvent.lostPointerCapture(button);
      await flush();
      expect(v.recorder.start).toHaveBeenCalledTimes(1);
      expect(v.recorder.discard).not.toHaveBeenCalled();
      await hidePage();
      expect(v.recorder.discard).toHaveBeenCalled();
      v.recorder.limits[0](); // the 30 s limit would have sent the clip
      await flush();
      expect(v.recorder.stop).not.toHaveBeenCalled();
      expect(f.api.transcribe).not.toHaveBeenCalled();
    });

    it(`${where}: holding Space and moving focus away cancels the hold; nothing is transcribed`, async () => {
      const f = fakeApi();
      const v = mount(f);
      await flush();
      const button = screen.getByRole("button", { name: mic });
      await fireEvent.keyDown(button, { key: " " });
      await flush();
      v.clock.t += 800;
      await fireEvent.blur(button);
      await flush();
      expect(v.recorder.discard).toHaveBeenCalled();
      await fireEvent.keyUp(document.body, { key: " " });
      v.recorder.limits[0]();
      await flush();
      expect(v.recorder.stop).not.toHaveBeenCalled();
      expect(f.api.transcribe).not.toHaveBeenCalled();
    });
  }

  it("a keyboard tap that latched the board mic keeps recording when focus moves", async () => {
    const f = fakeApi();
    const v = confirm(f);
    await flush();
    const button = screen.getByRole("button", { name: "Hold to re-say" });
    await fireEvent.keyDown(button, { key: " " });
    await flush();
    v.clock.t += 100;
    await fireEvent.keyUp(button, { key: " " });
    await fireEvent.blur(button);
    await flush();
    expect(v.recorder.discard).not.toHaveBeenCalled();
    expect(text(button).trim()).toBe("Stop");
  });
});

// --- posted -----------------------------------------------------------------------------

describe("posted", () => {
  it("posted_shows_stored_severity_and_high_line", async () => {
    const handlers = { onViewBoard: vi.fn(), onBackToJob: vi.fn() };
    const r = render(Posted, { props: { post: { ...POST, severity: "high" }, ...handlers } });
    expect(text(r.container)).toContain("Posted to the board");
    expect(text(r.container)).toContain(POST.question); // what was sent (the catalog line in session mode)
    const tag = r.container.querySelector(".st-tag")!;
    expect(text(tag).trim().toLowerCase()).toBe("high");
    expect(tag.classList.contains("is-high")).toBe(true);
    expect(text(r.container)).toContain("High severity · ask the simulated lead to review");
    const row = r.container.querySelector(".st-actions")!;
    expect([...row.querySelectorAll("button")].map((b) => text(b).trim())).toEqual(["View board", "Back to job"]);
    await fireEvent.click(screen.getByRole("button", { name: "Back to job" }));
    expect(handlers.onBackToJob).toHaveBeenCalled();
    cleanup();
    const low = render(Posted, { props: { post: { ...POST, severity: "low" }, ...handlers } });
    expect(text(low.container.querySelector(".st-tag")).trim().toLowerCase()).toBe("low");
    expect(text(low.container)).not.toContain("High severity");
  });
});

// --- feed -------------------------------------------------------------------------------

const p = (over: Partial<Post>): Post => ({ ...POST, ...over });

describe("feed", () => {
  it("feed_footer_not_tag", async () => {
    const f = fakeApi({
      posts: [
        p({ id: 1, question: "Torque on the rear wheel bearing nut?", severity: "high", status: "open", answer_count: 0 }),
        p({ id: 2, question: "Do we flush brake fluid on every pad job?", severity: "medium", status: "approved", answer_count: 2, approved: true }),
        p({ id: 3, question: "Where's the second lift's manual?", severity: "low", status: "answered", answer_count: 1 }),
      ],
    });
    const r = render(BoardFeed, { props: { api: f.api, employee: JORDAN, vehicles: ["Larch pickup", "Tarn sedan"], systems: ["Brakes"], now: () => NOW, onOpen: vi.fn() } });
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Open" })); // the feed opens on Open; show everything
    await flush();
    const cards = [...r.container.querySelectorAll(".st-card")];
    expect(cards.length).toBe(3);
    expect(cards[0].querySelector(".st-card-count")).toBeNull();
    expect(text(cards[1].querySelector(".st-card-count")).trim()).toBe("*2 answers");
    expect(text(cards[2].querySelector(".st-card-count")).trim()).toBe("*1 answer");
    for (const c of cards) {
      for (const t of c.querySelectorAll(".st-tag")) expect(text(t)).not.toMatch(/answer|\d/);
    }
    // status shows only as Open or Lead OK, in the same fixed-size tags as severity
    const tags = (c: Element) => [...c.querySelectorAll(".st-tag")].map((t) => text(t).trim());
    expect(tags(cards[0])).toEqual(["High", "Open"]);
    expect(tags(cards[1])).toEqual(["Medium", "Lead OK"]);
    expect(tags(cards[2])).toEqual(["Low"]);
    expect(cards[0].querySelector(".st-tag.is-high")).toBeTruthy();
    expect(cards[0].querySelector(".st-tag.is-open")).toBeTruthy();
    expect(cards[1].querySelector(".st-tag.is-lead")).toBeTruthy();
  });

  it("filters: Open, Mine, Answered, vehicle and system", async () => {
    const f = fakeApi();
    render(BoardFeed, { props: { api: f.api, employee: JORDAN, vehicles: ["Larch pickup", "Tarn sedan"], systems: ["Brakes", "Electrical"], now: () => NOW, onOpen: vi.fn() } });
    await flush();
    const chips = screen.getByRole("group", { name: "Filters" });
    expect([...chips.querySelectorAll("button")].map((b) => text(b).trim())).toEqual(["Open", "Mine", "Answered", "Larch pickup", "Tarn sedan", "Brakes", "Electrical"]);
    // the feed opens with Open selected
    expect(within(chips).getByRole("button", { name: "Open" }).getAttribute("aria-pressed")).toBe("true");
    expect(f.api.posts).toHaveBeenLastCalledWith({ status: "open" });
    await fireEvent.click(within(chips).getByRole("button", { name: "Open" }));
    await flush();
    expect(f.api.posts).toHaveBeenLastCalledWith({});
    await fireEvent.click(within(chips).getByRole("button", { name: "Answered" }));
    await fireEvent.click(within(chips).getByRole("button", { name: "Mine" }));
    await fireEvent.click(within(chips).getByRole("button", { name: "Tarn sedan" }));
    await fireEvent.click(within(chips).getByRole("button", { name: "Brakes" }));
    await flush();
    // Answered = has answers (answered or Lead OK): no status on the wire, filtered here
    expect(f.api.posts).toHaveBeenLastCalledWith({ author_id: "4417", vehicle: "Tarn sedan", system: "Brakes" });
  });

  it("Answered shows answered and Lead OK posts, not open ones", async () => {
    const f = fakeApi({
      posts: [
        p({ id: 1, question: "Open one", status: "open", answer_count: 0 }),
        p({ id: 2, question: "Lead OK one", status: "approved", answer_count: 2, approved: true }),
        p({ id: 3, question: "Answered one", status: "answered", answer_count: 1 }),
      ],
    });
    const r = render(BoardFeed, { props: { api: f.api, employee: JORDAN, vehicles: [], systems: [], now: () => NOW, onOpen: vi.fn() } });
    await flush();
    const questions = () => [...r.container.querySelectorAll(".st-card-q")].map((q) => text(q));
    expect(questions()).toEqual(["Open one"]);
    await fireEvent.click(screen.getByRole("button", { name: "Answered" }));
    await flush();
    expect(questions()).toEqual(["Lead OK one", "Answered one"]);
  });
});

// --- thread -----------------------------------------------------------------------------

function threadView(f: Fake, o: { employee?: Employee; pilot?: "team" | "session"; storage?: Storage; clock?: { t: number } } = {}) {
  const clock = o.clock ?? { t: 0 };
  const handlers = { onBack: vi.fn(), onSeen: vi.fn(), onSignedOut: vi.fn() };
  const recorder = fakeRecorder();
  const r = render(ThreadView, {
    props: {
      api: f.api, recorder, employee: o.employee ?? JORDAN, postId: 1, docs: DOCS,
      pilot: o.pilot ?? "team", lines: SCRIPT.board_replies,
      storage: o.storage ?? memStorage(), now: () => clock.t, clockNow: () => NOW, uuid: () => crypto.randomUUID(), ...handlers,
    },
  });
  return { ...r, ...handlers, clock, recorder, el: r.container };
}
const answersIn = (el: Element) => [...el.querySelectorAll("article.st-answer")];
const NO_NOTES: Thread = { ...THREAD, notes: [] };

describe("thread", () => {
  it("thread_lead_first", async () => {
    // The approved answer comes first even with fewer votes; the rest sort by Helpful votes.
    const answers: Answer[] = [
      { ...THREAD.answers[1], id: 11, votes: 5, approved: false, text: "Five votes" },
      { ...THREAD.answers[1], id: 12, votes: 9, approved: false, text: "Nine votes" },
      { ...THREAD.answers[0], id: 13, votes: 0, approved: true, text: "The lead's pick" },
    ];
    const f = fakeApi({ thread: { ...THREAD, answers, approval: { ...THREAD.approval!, answer_id: 13 } } });
    const t = threadView(f);
    await flush();
    const cards = answersIn(t.el);
    expect(cards.map((c) => text(c))).toEqual([expect.stringContaining("The lead's pick"), expect.stringContaining("Nine votes"), expect.stringContaining("Five votes")]);
    expect(cards[0].classList.contains("is-lead")).toBe(true);
    expect(cards.filter((c) => c.classList.contains("is-lead")).length).toBe(1);
    expect(text(cards[0])).toContain("Lead OK");
    // board answers never get stripe panels or hero numbers
    expect(t.el.querySelector(".st-hero, .st-hero-number")).toBeNull();
    for (const c of cards) expect(c.querySelector(".st-panel")).toBeNull();
    expect(sortAnswers(answers).map((a) => a.id)).toEqual([13, 12, 11]);
  });

  it("the thread shows who asked with their role, and the gate notice only when high", async () => {
    const f = fakeApi({ thread: { ...THREAD, severity: "high" } });
    const t = threadView(f);
    await flush();
    expect(text(t.el)).toContain("Jordan R. · Technician");
    const gate = t.el.querySelector(".gate.st-panel.is-caution");
    expect(text(gate)).toMatch(/High severity/);
    cleanup();
    const g = threadView(fakeApi());
    await flush();
    expect(g.el.querySelector(".gate")).toBeNull();
  });

  it("lead_controls_hidden_for_technician", async () => {
    // the thread fixture carries its note (answer 2), as a reloaded thread does
    expect(THREAD.notes.map((n) => [n.post_id, n.answer_id])).toEqual([[1, 2]]);
    const t = threadView(fakeApi());
    await flush();
    expect(screen.queryByRole("button", { name: "Approve" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Add note to document" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Remove note" })).toBeNull();
    expect(screen.getAllByRole("button", { name: /^Helpful · \d+$/ }).length).toBe(2);
    expect(text(t.el)).toContain("Added from the board by Dana M.");
    cleanup();
    const lead = threadView(fakeApi(), { employee: DANA });
    await flush();
    expect(screen.getAllByRole("button", { name: "Approve" }).length).toBe(1); // only the unapproved answer
    expect(screen.getAllByRole("button", { name: "Add note to document" }).length).toBe(1);
    expect(screen.getByRole("button", { name: "Remove note" })).toBeTruthy();
    // each answer's buttons share one paired row
    const row = answersIn(lead.el)[0].querySelector(".st-actions")!;
    expect([...row.querySelectorAll("button")].map((b) => text(b).trim())).toEqual(["Helpful · 0", "Add note to document"]);
  });

  it("Helpful votes and lead approval go to the API", async () => {
    const f = fakeApi();
    threadView(f, { employee: DANA });
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Helpful · 1" }));
    await flush();
    expect(f.api.vote).toHaveBeenCalledWith(1);
    expect(screen.getByRole("button", { name: "Helpful · 7" })).toBeTruthy();
    await fireEvent.click(screen.getByRole("button", { name: "Approve" }));
    await flush();
    expect(f.api.approve).toHaveBeenCalledWith(1);
    expect(f.api.post).toHaveBeenCalledTimes(2); // reloaded after approval
  });

  it("the composer mic transcribes only; the typed or said answer is sent", async () => {
    const f = fakeApi();
    const t = threadView(f);
    await flush();
    await hold("Hold to say your answer", t.clock);
    f.transcribes[0].resolve(heard("check the service binder"));
    await flush();
    const box = screen.getByRole("textbox", { name: "Your answer" }) as HTMLInputElement;
    expect(box.value).toBe("check the service binder");
    expect(f.api.ask).not.toHaveBeenCalled();
    await fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
    await flush();
    expect(f.api.answer).toHaveBeenCalledWith(1, "check the service binder");
    expect(box.value).toBe("");
  });

  it("session mode: a matching reply sends the catalog line; an off-script one offers the lines", async () => {
    const f = fakeApi({ mode: "session" });
    const t = threadView(f, { pilot: "session" });
    await flush();
    await hold("Hold to say your answer", t.clock);
    f.transcribes[0].resolve(heard("never guess a torque value ask the shop foreman before you start"));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
    await flush();
    expect(f.api.answer).toHaveBeenCalledWith(1, "Never guess a torque value. Ask the shop foreman before you start.");
    await fireEvent.input(screen.getByRole("textbox", { name: "Your answer" }), { target: { value: "use the big wrench" } });
    await fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
    await flush();
    expect(f.api.answer).toHaveBeenCalledTimes(1);
    expect(text(t.el)).toContain("That wasn't one of the scripted lines.");
    const lines = screen.getByRole("group", { name: "Scripted lines" });
    expect(within(lines).getAllByRole("button").length).toBe(3);
  });

  it("a busy service keeps the typed answer", async () => {
    const f = fakeApi();
    f.api.answer.mockRejectedValueOnce(new ApiError("busy", "busy", 409));
    const t = threadView(f);
    await flush();
    await fireEvent.input(screen.getByRole("textbox", { name: "Your answer" }), { target: { value: "binder page 41" } });
    await fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
    await flush();
    expect(text(t.el)).toContain(BUSY_LINE);
    expect((screen.getByRole("textbox", { name: "Your answer" }) as HTMLInputElement).value).toBe("binder page 41");
  });

  it("a failed refresh after a posted answer doesn't report the answer as failed", async () => {
    const f = fakeApi({ thread: NO_NOTES });
    const t = threadView(f);
    await flush();
    f.api.post.mockRejectedValueOnce(new ApiError("internal_error", "x", 0));
    await fireEvent.input(screen.getByRole("textbox", { name: "Your answer" }), { target: { value: "binder page 41" } });
    await fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
    await flush();
    expect(f.api.answer).toHaveBeenCalledTimes(1);
    expect(text(t.el)).not.toContain("That didn't go through");
    expect((screen.getByRole("textbox", { name: "Your answer" }) as HTMLInputElement).value).toBe("");
    expect(answersIn(t.el).some((a) => text(a).includes("binder page 41"))).toBe(true); // shown as posted
    expect(text(t.el)).toContain("Couldn't refresh the thread");
    await fireEvent.click(screen.getByRole("button", { name: "Refresh" }));
    await flush();
    expect(f.api.post).toHaveBeenCalledTimes(3);
    expect(f.api.answer).toHaveBeenCalledTimes(1);
    expect(text(t.el)).not.toContain("Couldn't refresh the thread");
  });

  it("viewing my own post records the last view and reports it", async () => {
    const storage = memStorage();
    const t = threadView(fakeApi(), { storage });
    await flush();
    expect(readSeen(storage)).toEqual({ "1": THREAD.latest_reply_at });
    expect(t.onSeen).toHaveBeenCalled();
    cleanup();
    const other = memStorage();
    threadView(fakeApi({ thread: { ...THREAD, author: { id: "9999", name: "Sam K.", role: "technician" } } }), { storage: other });
    await flush();
    expect(readSeen(other)).toEqual({});
  });
});

// --- notes ------------------------------------------------------------------------------

const brakesPost = (over: Partial<Post> = {}): Post => ({ ...POST, vehicle: "Tarn sedan", system: "Brakes", job: null, ...over });

describe("notes", () => {
  it("note_targets_limited", () => {
    const docs = [...DOCS, { ...DOCS[0], doc: "invented-real-doc", synthetic: false }];
    const ids = (post: Post) => noteTargets(post, docs).map((d) => d.doc);
    expect(ids(brakesPost())).toEqual(["brake-fluid-flush", "front-brake-pads", "rear-brake-pads"]);
    expect(ids(brakesPost({ job: "front-brake-pads" }))).toEqual(["front-brake-pads"]);
    const anything = ids(brakesPost({ vehicle: null, system: null }));
    expect(anything).not.toContain("osha-brake-clutch-asbestos");
    expect(anything).not.toContain("invented-real-doc");
    expect(anything).toContain("shop-safety");
    expect(ids(brakesPost({ vehicle: "Larch pickup", system: "Fluids & filters" }))).toEqual(["transmission-fluid-service", "engine-air-filter", "oil-change-larch"]);
    // the OSHA bulletin stays out by id even if it were ever marked synthetic
    const marked = docs.map((d) => (d.doc === "osha-brake-clutch-asbestos" ? { ...d, synthetic: true } : d));
    for (const post of [brakesPost(), brakesPost({ vehicle: null, system: "Shop safety" }), brakesPost({ vehicle: null, system: null })]) {
      expect(noteTargets(post, marked).map((d) => d.doc)).not.toContain("osha-brake-clutch-asbestos");
    }
  });

  it("note_dialog_confirms_scope", async () => {
    const f = fakeApi();
    const handlers = { onDone: vi.fn(), onCancel: vi.fn() };
    const r = render(NoteDialog, { props: { api: f.api, post: brakesPost(), answer: THREAD.answers[0], docs: DOCS, ...handlers } });
    const dialog = screen.getByRole("dialog", { name: "Add note to document" });
    const radios = within(dialog).getAllByRole("radio").map((x) => x.getAttribute("value"));
    expect(radios).toEqual(["brake-fluid-flush", "front-brake-pads", "rear-brake-pads"]);
    const add = within(dialog).getByRole("button", { name: "Add note" }) as HTMLButtonElement;
    expect(add.disabled).toBe(true);
    await fireEvent.click(within(dialog).getByRole("radio", { name: /Front brake pad replacement/ }));
    const scope = r.container.querySelector(".scope")!;
    expect(text(scope)).toContain("Tarn sedan");
    expect(text(scope)).toContain("Brakes");
    expect(text(scope)).toMatch(/Job\s*No job/);
    expect(add.disabled).toBe(true); // a target alone is not enough: the lead confirms the scope
    await fireEvent.click(within(dialog).getByRole("checkbox", { name: /I confirm this vehicle, system and job/ }));
    expect(add.disabled).toBe(false);
    // changing the target clears the confirmation
    await fireEvent.click(within(dialog).getByRole("radio", { name: /Brake fluid flush/ }));
    expect(add.disabled).toBe(true);
    await fireEvent.click(within(dialog).getByRole("radio", { name: /Front brake pad replacement/ }));
    await fireEvent.click(within(dialog).getByRole("checkbox", { name: /I confirm/ }));
    await fireEvent.click(add);
    await flush();
    expect(f.api.addNote).toHaveBeenCalledWith(2, {
      target_doc: "front-brake-pads",
      confirmed_scope: { vehicle: "Tarn sedan", system: "Brakes", job: null },
    });
    expect(handlers.onDone).toHaveBeenCalledWith(NOTE);
  });

  it("the note dialog takes focus, traps Tab, closes on Escape and gives focus back", async () => {
    const t = threadView(fakeApi({ thread: NO_NOTES }), { employee: DANA });
    await flush();
    const opener = screen.getByRole("button", { name: "Add note to document" });
    opener.focus();
    await fireEvent.click(opener);
    await flush();
    const dialog = screen.getByRole("dialog", { name: "Add note to document" });
    expect(dialog.contains(document.activeElement)).toBe(true);
    const focusables = [...dialog.querySelectorAll<HTMLElement>("input:not([disabled]), button:not([disabled])")];
    const first = focusables[0];
    const last = focusables[focusables.length - 1];
    last.focus();
    await fireEvent.keyDown(dialog, { key: "Tab" });
    expect(document.activeElement).toBe(first);
    first.focus();
    await fireEvent.keyDown(dialog, { key: "Tab", shiftKey: true });
    expect(document.activeElement).toBe(last);
    await fireEvent.keyDown(dialog, { key: "Escape" });
    await flush();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(screen.getByRole("button", { name: "Add note to document" }));
    void t;
  });

  it("a 401 from Add note signs the person out", async () => {
    const f = fakeApi();
    f.api.addNote.mockRejectedValueOnce(new ApiError("unauthorized", "Sign in as a person on the roster.", 401));
    const onSignedOut = vi.fn();
    render(NoteDialog, { props: { api: f.api, post: brakesPost({ job: "front-brake-pads" }), answer: THREAD.answers[0], docs: DOCS, onDone: vi.fn(), onCancel: vi.fn(), onSignedOut } });
    const dialog = screen.getByRole("dialog");
    await fireEvent.click(within(dialog).getByRole("checkbox", { name: /I confirm/ }));
    await fireEvent.click(within(dialog).getByRole("button", { name: "Add note" }));
    await flush();
    expect(onSignedOut).toHaveBeenCalled();
    expect(text(dialog)).not.toContain("Couldn't add the note");
  });

  it("a post with a job notes only that job, with the job in the confirmed scope", async () => {
    const f = fakeApi();
    render(NoteDialog, { props: { api: f.api, post: brakesPost({ job: "front-brake-pads" }), answer: THREAD.answers[0], docs: DOCS, onDone: vi.fn(), onCancel: vi.fn() } });
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getAllByRole("radio").length).toBe(1);
    expect(text(dialog)).toMatch(/Job\s*Front brake pad replacement/);
    await fireEvent.click(within(dialog).getByRole("checkbox", { name: /I confirm/ }));
    await fireEvent.click(within(dialog).getByRole("button", { name: "Add note" }));
    await flush();
    expect(f.api.addNote.mock.calls[0][1]).toEqual({
      target_doc: "front-brake-pads",
      confirmed_scope: { vehicle: "Tarn sedan", system: "Brakes", job: "front-brake-pads" },
    });
  });

  it("remove_note_for_lead", async () => {
    const f = fakeApi({ thread: NO_NOTES });
    const t = threadView(f, { employee: DANA });
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Add note to document" }));
    const dialog = screen.getByRole("dialog", { name: "Add note to document" });
    await fireEvent.click(within(dialog).getAllByRole("radio")[0]);
    await fireEvent.click(within(dialog).getByRole("checkbox", { name: /I confirm/ }));
    await fireEvent.click(within(dialog).getByRole("button", { name: "Add note" }));
    await flush();
    expect(screen.queryByRole("dialog")).toBeNull();
    const note = t.el.querySelector(".note")!;
    expect(text(note)).toContain("Added from the board by Dana M., 2026-11-10");
    expect(text(note)).toContain("Front brake pad replacement");
    await fireEvent.click(screen.getByRole("button", { name: "Remove note" }));
    await flush();
    expect(f.api.removeNote).toHaveBeenCalledWith(1);
    expect(t.el.querySelector(".note")).toBeNull();
  });

  it("Remove note works on a reloaded thread's notes", async () => {
    const f = fakeApi();
    const t = threadView(f, { employee: DANA });
    await flush();
    const cards = answersIn(t.el);
    expect(cards[0].querySelector(".note")).toBeTruthy(); // under the answer it came from
    expect(cards[1].querySelector(".note")).toBeNull();
    await fireEvent.click(screen.getByRole("button", { name: "Remove note" }));
    await flush();
    expect(f.api.removeNote).toHaveBeenCalledWith(NOTE.note_id);
    expect(t.el.querySelector(".note")).toBeNull();
  });

  it("simulated_label_on_board_and_notes", async () => {
    const label = (el: Element) => expect(text(el)).toContain("Simulated roles");
    const f = fakeApi();
    label(render(BoardFeed, { props: { api: f.api, employee: JORDAN, vehicles: [], systems: [], now: () => NOW, onOpen: vi.fn() } }).container);
    cleanup();
    label(confirm(f).el);
    cleanup();
    label(render(Posted, { props: { post: POST, onViewBoard: vi.fn(), onBackToJob: vi.fn() } }).container);
    cleanup();
    label(render(SignIn, { props: { api: f.api, onSignedIn: vi.fn() } }).container);
    cleanup();
    const t = threadView(f, { employee: DANA });
    await flush();
    label(t.el.querySelector(".thread-head")!);
    label(t.el.querySelector(".note")!);
    await fireEvent.click(screen.getByRole("button", { name: "Add note to document" }));
    label(screen.getByRole("dialog"));
  });
});

// --- sign-in ----------------------------------------------------------------------------

describe("sign-in", () => {
  it("roles_simulated_notice", async () => {
    const f = fakeApi();
    const onSignedIn = vi.fn();
    const r = render(SignIn, { props: { api: f.api, onSignedIn } });
    expect(text(r.container)).toContain("Pilot roles are simulated: sign in as any person on the list");
    const id = screen.getByRole("textbox", { name: "Employee ID" });
    await fireEvent.input(id, { target: { value: "0000" } });
    await fireEvent.click(screen.getByRole("button", { name: "Look up" }));
    await flush();
    expect(text(r.container)).toContain("That ID isn't on the roster.");
    await fireEvent.input(id, { target: { value: "4417" } });
    await fireEvent.click(screen.getByRole("button", { name: "Look up" }));
    await flush();
    expect(text(r.container)).toContain("That's");
    expect(text(r.container)).toContain("Jordan R.");
    expect(text(r.container)).toContain("Technician · Bay 3");
    await fireEvent.click(screen.getByRole("button", { name: "Not you?" }));
    expect(f.api.signout).toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Continue" })).toBeNull();
    await fireEvent.click(screen.getByRole("button", { name: "Look up" }));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(onSignedIn).toHaveBeenCalledWith(JORDAN);
  });

  it("lists the people on the fictional roster; picking one fills the ID", async () => {
    const f = fakeApi();
    render(SignIn, { props: { api: f.api, onSignedIn: vi.fn() } });
    await flush();
    const list = screen.getByRole("group", { name: "People on the roster" });
    const people = within(list).getAllByRole("button").map((b) => text(b).replace(/\s+/g, " ").trim());
    expect(people).toEqual(ROSTER.roster.map((e) => `${e.name} ${e.role === "lead" ? "Lead" : "Technician"} · ${e.bay} · ID ${e.id}`));
    await fireEvent.click(within(list).getByRole("button", { name: /Dana M\./ }));
    expect((screen.getByRole("textbox", { name: "Employee ID" }) as HTMLInputElement).value).toBe("5120");
    expect(f.api.signin).not.toHaveBeenCalled();
  });
});

// --- badge ------------------------------------------------------------------------------

describe("badge", () => {
  it("badge_counts_unseen_answers", () => {
    const posts = [
      p({ id: 1, latest_answer_at: "2026-11-10T05:10:00+00:00", latest_reply_at: "2026-11-10T05:10:00+00:00" }), // seen at 05:05, newer since: counts
      p({ id: 2, latest_answer_at: "2026-11-10T05:05:00+00:00", latest_reply_at: "2026-11-10T05:05:00+00:00" }), // seen exactly: no
      p({ id: 3, latest_answer_at: "2026-11-10T05:01:00+00:00", latest_reply_at: "2026-11-10T05:01:00+00:00" }), // never viewed: counts
      p({ id: 4, latest_answer_at: null, latest_reply_at: null, answer_count: 0 }), // no answers: no
    ];
    const storage = memStorage();
    markSeen(storage, 1, "2026-11-10T05:05:00+00:00");
    markSeen(storage, 2, "2026-11-10T05:05:00+00:00");
    expect(unseenCount(posts, readSeen(storage))).toBe(2);
    // blocked or corrupt storage never throws
    const broken = { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("blocked"); } } as unknown as Storage;
    expect(readSeen(broken)).toEqual({});
    expect(() => markSeen(broken, 1, "x")).not.toThrow();
    storage.setItem(SEEN_KEY, "{not json");
    expect(readSeen(storage)).toEqual({});
  });
});

describe("identical pointer", () => {
  it("compares the post with the Ask wire text (the catalog line in session mode), by the board's match", () => {
    const draft = { question: "whats the torque on the rear wheel bearing nut", vehicle: "Tarn sedan", job: null, from: "r1", asked: "What's the torque on the rear wheel bearing nut?" };
    expect(sameAsAsked(draft, { question: "what's the torque on the  rear wheel bearing nut?", vehicle: "Tarn sedan", job: null })).toBe(true);
    // punctuation, sides and numbers are part of the board's key
    expect(sameAsAsked(draft, { question: "What's the torque on the rear wheel bearing nut", vehicle: "Tarn sedan", job: null })).toBe(false);
    expect(sameAsAsked(draft, { question: draft.asked, vehicle: null, job: null })).toBe(false);
    expect(sameAsAsked(draft, { question: draft.asked, vehicle: "Tarn sedan", job: "front-brake-pads" })).toBe(false);
  });
});

// --- the app shell ------------------------------------------------------------------------

function shell(f: Fake, o: { storage?: Storage; signedIn?: Employee; pollMs?: number; tipKeeper?: TipKeeper } = {}) {
  const storage = o.storage ?? memStorage();
  if (o.signedIn) storage.setItem(EMPLOYEE_KEY, JSON.stringify(o.signedIn));
  const session = createSession(storage);
  const clock = { t: 0 };
  const recorder = fakeRecorder();
  const r = render(Shell, {
    props: { api: f.api, recorder, session, storage, now: () => clock.t, clockNow: () => NOW, uuid: () => crypto.randomUUID(), pollMs: o.pollMs, tipKeeper: o.tipKeeper },
  });
  return { ...r, session, storage, clock, recorder, el: r.container };
}
const tab = (name: RegExp) => screen.getByRole("tab", { name });

/** The created post as the server returns it: what was sent, under the fixture's id. */
const echo = (req: PostRequest, over: Partial<Post> = {}): Post => ({
  ...POST, question: req.question, vehicle: req.vehicle ?? null, job: req.job ?? null, ...over,
});

/** Ask a typed question that the docs miss (request `i` of the fake), so the answer offers Post to board. */
async function askMiss(f: Fake, i: number, q: string) {
  if (screen.queryByRole("button", { name: "Type" })) await fireEvent.click(screen.getByRole("button", { name: "Type" }));
  await flush();
  await fireEvent.input(screen.getByRole("textbox", { name: "Question" }), { target: { value: q } });
  await fireEvent.click(screen.getByRole("button", { name: "Send" }));
  await flush();
  f.asks[i].d.resolve({ ...fx<AskResponse>("ask-none-board"), request_id: f.asks[i].req.request_id, heard: q, board: null });
  await flush();
}
/** Sign in through the Board's sign-in screen, after Switch person when `switching`. */
async function signInAs(who: Employee, switching = false) {
  if (switching) {
    await fireEvent.click(screen.getByRole("button", { name: "Switch person" }));
    await flush();
  }
  await fireEvent.input(screen.getByRole("textbox", { name: "Employee ID" }), { target: { value: who.id } });
  await fireEvent.click(screen.getByRole("button", { name: "Look up" }));
  await flush();
  await fireEvent.click(screen.getByRole("button", { name: "Continue" }));
  await flush();
}

describe("app shell", () => {
  it("has the header and Ask, Board and Docs tabs; Docs is a placeholder", async () => {
    const s = shell(fakeApi());
    await flush();
    expect(text(s.el.querySelector("header"))).toContain("ShopTalk");
    expect(screen.getByRole("button", { name: /^Vehicle:/ })).toBeTruthy();
    expect(screen.getAllByRole("tab").map((t) => text(t).trim())).toEqual(["Ask", "Board", "Docs"]);
    expect(tab(/Ask/).getAttribute("aria-selected")).toBe("true");
    await fireEvent.click(tab(/Docs/));
    await flush();
    expect(text(s.el)).toMatch(/Docs/);
    expect(screen.queryByRole("button", { name: /hold to ask/i })).toBeNull();
  });

  it("the Board tab asks who you are first, then shows the feed; Switch person signs out", async () => {
    const f = fakeApi();
    const s = shell(f);
    await flush();
    expect(screen.queryByRole("button", { name: "Switch person" })).toBeNull();
    await fireEvent.click(tab(/Board/));
    await flush();
    expect(text(s.el)).toContain("Pilot roles are simulated: sign in as any person on the list");
    await fireEvent.input(screen.getByRole("textbox", { name: "Employee ID" }), { target: { value: "4417" } });
    await fireEvent.click(screen.getByRole("button", { name: "Look up" }));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    await flush();
    expect(s.session.get().employee).toEqual(JORDAN);
    expect(s.el.querySelectorAll(".st-card").length).toBe(1);
    await fireEvent.click(screen.getByRole("button", { name: "Switch person" }));
    await flush();
    expect(f.api.signout).toHaveBeenCalled();
    expect(s.session.get().employee).toBeNull();
    expect(screen.getByRole("textbox", { name: "Employee ID" })).toBeTruthy();
  });

  it("leaving Ask mid-recording abandons the recording (the mic is shared with the board)", async () => {
    const f = fakeApi();
    const s = shell(f);
    await flush();
    await fireEvent.pointerDown(screen.getByRole("button", { name: /hold to ask/i }));
    await flush();
    expect(s.recorder.start).toHaveBeenCalledTimes(1);
    await fireEvent.click(tab(/Board/));
    await flush();
    expect(s.recorder.discard).toHaveBeenCalled();
    expect(f.api.transcribe).not.toHaveBeenCalled();
  });

  it("a remembered person is signed in again with the API at start", async () => {
    const f = fakeApi();
    shell(f, { signedIn: JORDAN });
    await flush();
    expect(f.api.signin).toHaveBeenCalledWith("4417");
    expect(screen.getByRole("button", { name: "Switch person" })).toBeTruthy();
  });

  it("a remembered person's late lookup after Switch person never sends the next write as them", async () => {
    // The real API client over a routed fetch: Jordan's resume lookup stalls; Switch person, Dana
    // signs in, then Jordan's lookup resolves. Dana is shown and the next write is sent as Dana.
    const json = (b: unknown, status = 200) => new Response(JSON.stringify(b), { status, headers: { "content-type": "application/json" } });
    const stalled: ((r: Response) => void)[] = [];
    const fetchImpl = vi.fn((url: string, init?: RequestInit) => {
      const path = url.split("?")[0];
      const method = init?.method ?? "GET";
      if (path === "/api/signin") {
        const who = (JSON.parse(String(init?.body)) as { id: string }).id;
        if (who === JORDAN.id) return new Promise<Response>((r) => stalled.push(r));
        return Promise.resolve(json(DANA));
      }
      const routes: Record<string, unknown> = {
        "GET /api/vehicles": fx("vehicles"), "GET /api/mode": fx("mode"), "GET /api/docs": { documents: DOCS },
        "GET /api/roster": ROSTER, "GET /api/board/posts": { posts: [POST] }, "POST /api/board/posts": POST,
      };
      return Promise.resolve(json(routes[`${method} ${path}`] ?? {}));
    });
    const d = document.implementation.createHTMLDocument("t");
    const meta = d.createElement("meta");
    meta.setAttribute("name", "shoptalk-token");
    meta.setAttribute("content", "a".repeat(64));
    d.head.appendChild(meta);
    const api = createApi(fetchImpl as unknown as typeof fetch, d);
    const storage = memStorage();
    storage.setItem(EMPLOYEE_KEY, JSON.stringify(JORDAN));
    const session = createSession(storage);
    render(Shell, { props: { api, recorder: fakeRecorder(), session, storage, now: () => 0, clockNow: () => NOW, uuid: () => crypto.randomUUID(), pollMs: 1e9 } });
    await flush();
    expect(stalled.length).toBe(1); // Jordan's resume lookup is in flight
    await fireEvent.click(tab(/Board/));
    await fireEvent.click(screen.getByRole("button", { name: "Switch person" }));
    await flush();
    await fireEvent.input(screen.getByRole("textbox", { name: "Employee ID" }), { target: { value: DANA.id } });
    await fireEvent.click(screen.getByRole("button", { name: "Look up" }));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    await flush();
    stalled[0](json(JORDAN));
    await flush();
    expect(session.get().employee).toEqual(DANA);
    expect(screen.getByRole("button", { name: "Switch person" }).getAttribute("title")).toBe("Signed in as Dana M.");
    await api.createPost({ question: "q", idempotency_key: "k" });
    const [, init] = fetchImpl.mock.calls[fetchImpl.mock.calls.length - 1] as [string, RequestInit];
    expect(new Headers(init.headers).get("X-Employee-Id")).toBe(DANA.id);
  });

  it("a lookup that resolves after an ID edit or leaving sign-in never signs anyone in", async () => {
    const f = fakeApi();
    const late: Deferred<Employee>[] = [];
    f.api.signin.mockImplementation(() => {
      const d = deferred<Employee>();
      late.push(d);
      return d.promise;
    });
    const onSignedIn = vi.fn();
    const r = render(SignIn, { props: { api: f.api, onSignedIn } });
    const id = screen.getByRole("textbox", { name: "Employee ID" });
    await fireEvent.input(id, { target: { value: JORDAN.id } });
    await fireEvent.click(screen.getByRole("button", { name: "Look up" }));
    await flush();
    await fireEvent.input(id, { target: { value: DANA.id } }); // the ID changed: Jordan's lookup is stale
    late[0].resolve(JORDAN);
    await flush();
    expect(screen.queryByRole("button", { name: "Continue" })).toBeNull();
    expect(text(r.container)).not.toContain("Jordan R.Technician");
    await fireEvent.click(screen.getByRole("button", { name: "Look up" }));
    await flush();
    r.unmount(); // leaving sign-in while Dana's lookup is in flight
    late[1].resolve(DANA);
    await flush();
    expect(f.api.setEmployee).not.toHaveBeenCalled();
    expect(onSignedIn).not.toHaveBeenCalled();
  });

  it("Ask's Post to board opens sign-in, then Confirm with the question as heard and the answer's tags", async () => {
    const f = fakeApi();
    const s = shell(f);
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Type" }));
    await flush();
    await fireEvent.input(screen.getByRole("textbox", { name: "Question" }), { target: { value: "rear wheel bearing nut torque" } });
    await fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await flush();
    f.asks[0].d.resolve({ ...fx<AskResponse>("ask-none-board"), heard: "rear wheel bearing nut torque", board: null });
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Post to board" }));
    await flush();
    expect(tab(/Board/).getAttribute("aria-selected")).toBe("true");
    await fireEvent.input(screen.getByRole("textbox", { name: "Employee ID" }), { target: { value: "4417" } });
    await fireEvent.click(screen.getByRole("button", { name: "Look up" }));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    await flush();
    expect(question().value).toBe("rear wheel bearing nut torque");
    expect(screen.getByRole("button", { name: "Remove Tarn sedan" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Remove Front brake pad replacement" })).toBeTruthy();
    await fireEvent.click(postButton());
    await flush();
    expect(f.creates[0].req).toMatchObject({ question: "rear wheel bearing nut torque", vehicle: "Tarn sedan", job: "front-brake-pads" });
    f.creates[0].d.resolve(echo(f.creates[0].req, { severity: "high" }));
    await flush();
    expect(text(s.el)).toContain("High severity · ask the simulated lead to review");
    await fireEvent.click(screen.getByRole("button", { name: "Back to job" }));
    await flush();
    expect(tab(/Ask/).getAttribute("aria-selected")).toBe("true");
    // the Ask answer is still there, now pointing at the new post instead of offering a second post
    expect(screen.queryByRole("button", { name: "Post to board" })).toBeNull();
    expect(s.session.get().history[0].posted).toMatchObject({ post_id: POST.id, severity: "high", identical: true });
    await fireEvent.click(screen.getByRole("button", { name: "Open on board" }));
    await flush();
    expect(f.api.post).toHaveBeenLastCalledWith(POST.id);
    expect(f.creates.length).toBe(1);
  });

  for (const [change, edit] of [
    ["an edited question", async () => fireEvent.input(question(), { target: { value: "rear wheel bearing nut torque on the Tarn" } })],
    ["a removed vehicle tag", async () => fireEvent.click(screen.getByRole("button", { name: "Remove Tarn sedan" }))],
    ["a removed job tag", async () => fireEvent.click(screen.getByRole("button", { name: "Remove Front brake pad replacement" }))],
  ] as const) {
    it(`a post with ${change} is not marked identical to the Ask question`, async () => {
      const f = fakeApi();
      const s = shell(f, { signedIn: JORDAN });
      await flush();
      await askMiss(f, 0, "rear wheel bearing nut torque");
      await fireEvent.click(screen.getByRole("button", { name: "Post to board" }));
      await flush();
      await edit();
      await fireEvent.click(postButton());
      await flush();
      f.creates[0].d.resolve(echo(f.creates[0].req));
      await flush();
      await fireEvent.click(screen.getByRole("button", { name: "Back to job" }));
      await flush();
      expect(s.session.get().history[0].posted).toMatchObject({ post_id: POST.id, identical: false });
      // the answer offers the related thread and still offers Post to board, not Open on board
      expect(screen.queryByRole("button", { name: "Open on board" })).toBeNull();
      expect(screen.getByRole("button", { name: "Post to board" })).toBeTruthy();
      expect(screen.getByRole("button", { name: "View thread" })).toBeTruthy();
    });
  }

  it("a post that differs only in case and spacing is still identical (the board's own match)", async () => {
    const f = fakeApi();
    const s = shell(f, { signedIn: JORDAN });
    await flush();
    await askMiss(f, 0, "rear wheel bearing nut torque");
    await fireEvent.click(screen.getByRole("button", { name: "Post to board" }));
    await flush();
    await fireEvent.input(question(), { target: { value: "  Rear wheel   BEARING nut torque " } });
    await fireEvent.click(postButton());
    await flush();
    f.creates[0].d.resolve(echo(f.creates[0].req));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Back to job" }));
    await flush();
    expect(s.session.get().history[0].posted).toMatchObject({ identical: true });
    expect(screen.getByRole("button", { name: "Open on board" })).toBeTruthy();
  });

  it("a post that completes after Cancel leaves the next draft's view alone", async () => {
    const f = fakeApi();
    const s = shell(f, { signedIn: JORDAN });
    await flush();
    await askMiss(f, 0, "rear wheel bearing nut torque");
    await fireEvent.click(screen.getByRole("button", { name: "Post to board" }));
    await flush();
    await fireEvent.click(postButton());
    await flush();
    expect(f.creates.length).toBe(1);
    await fireEvent.click(screen.getByRole("button", { name: "Cancel" })); // leaves while the post is pending
    await flush();
    expect(tab(/Ask/).getAttribute("aria-selected")).toBe("true");
    await askMiss(f, 1, "spark plug torque");
    await fireEvent.click(screen.getByRole("button", { name: "Post to board" }));
    await flush();
    expect(question().value).toBe("spark plug torque");
    f.creates[0].d.resolve(POST);
    await flush();
    // the new draft is still on screen, not the old post's Posted screen
    expect(question().value).toBe("spark plug torque");
    expect(text(s.el)).not.toContain("Posted to the board");
    // the committed post is still acknowledged on the answer it came from, and only there
    const byId = (id: string) => s.session.get().history.find((h) => h.response.request_id === id);
    expect(byId(f.asks[0].req.request_id)?.posted).toMatchObject({ post_id: POST.id });
    expect(byId(f.asks[1].req.request_id)?.posted ?? null).toBeNull();
  });

  it("a post refused as signed out after Switch person leaves the new person signed in", async () => {
    const f = fakeApi();
    const s = shell(f, { signedIn: JORDAN });
    await flush();
    await askMiss(f, 0, "rear wheel bearing nut torque");
    await fireEvent.click(screen.getByRole("button", { name: "Post to board" }));
    await flush();
    await fireEvent.click(postButton());
    await flush();
    await signInAs(DANA, true);
    f.creates[0].d.reject(new ApiError("unauthorized", "Sign in as a person on the roster.", 401));
    await flush();
    expect(s.session.get().employee).toEqual(DANA);
    expect(screen.getByRole("button", { name: "Switch person" }).getAttribute("title")).toBe("Signed in as Dana M.");
  });

  it("a thread answer refused as signed out after Switch person leaves the new person signed in", async () => {
    const f = fakeApi();
    const late = deferred<Answer>();
    f.api.answer.mockImplementationOnce(() => late.promise);
    const s = shell(f, { signedIn: JORDAN });
    await flush();
    await fireEvent.click(tab(/Board/));
    await flush();
    await fireEvent.click(screen.getByText(POST.question));
    await flush();
    await fireEvent.input(screen.getByRole("textbox", { name: "Your answer" }), { target: { value: "binder page 41" } });
    await fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
    await flush();
    expect(f.api.answer).toHaveBeenCalledTimes(1);
    await signInAs(DANA, true);
    late.reject(new ApiError("unauthorized", "Sign in as a person on the roster.", 401));
    await flush();
    expect(s.session.get().employee).toEqual(DANA);
  });

  const CANONICAL = "It isn't in our documents. Ask the shop foreman before you start.";
  const VARIANT = "It's not in our documents. Ask the shop foreman before you start.";

  it("session mode: a typed approved variant of a reply is sent as its canonical line", async () => {
    expect(SCRIPT.board_replies.find((l) => l.text === CANONICAL)?.variants).toContain(VARIANT);
    const f = fakeApi({ mode: "session" });
    const s = shell(f, { signedIn: JORDAN });
    await flush();
    await fireEvent.click(tab(/Board/));
    await flush();
    await fireEvent.click(screen.getByText(POST.question));
    await flush();
    await fireEvent.input(screen.getByRole("textbox", { name: "Your answer" }), { target: { value: VARIANT } });
    await fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
    await flush();
    expect(text(s.el)).not.toContain("That wasn't one of the scripted lines.");
    expect(f.api.answer).toHaveBeenCalledWith(POST.id, CANONICAL);
  });

  it("session mode: a reply heard as an approved variant fills in and sends the canonical line", async () => {
    const f = fakeApi({ mode: "session" });
    const s = shell(f, { signedIn: JORDAN });
    await flush();
    await fireEvent.click(tab(/Board/));
    await flush();
    await fireEvent.click(screen.getByText(POST.question));
    await flush();
    await hold("Hold to say your answer", s.clock);
    f.transcribes[0].resolve(heard(VARIANT));
    await flush();
    expect(text(s.el)).not.toContain("That wasn't one of the scripted lines.");
    expect((screen.getByRole("textbox", { name: "Your answer" }) as HTMLInputElement).value).toBe(CANONICAL);
    await fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
    await flush();
    expect(f.api.answer).toHaveBeenCalledWith(POST.id, CANONICAL);
  });

  it("Switch person drops the previous person's view", async () => {
    const f = fakeApi();
    shell(f, { signedIn: JORDAN });
    await flush();
    await fireEvent.click(tab(/Board/));
    await flush();
    await fireEvent.click(screen.getByText(POST.question));
    await flush();
    expect(screen.getByRole("button", { name: "‹ Board" })).toBeTruthy();
    await fireEvent.click(screen.getByRole("button", { name: "Switch person" }));
    await flush();
    await fireEvent.input(screen.getByRole("textbox", { name: "Employee ID" }), { target: { value: "5120" } });
    await fireEvent.click(screen.getByRole("button", { name: "Look up" }));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    await flush();
    expect(screen.queryByRole("button", { name: "‹ Board" })).toBeNull();
    expect(screen.getByRole("group", { name: "Filters" })).toBeTruthy();
  });

  it("Ask's Open on board opens that post's thread", async () => {
    const f = fakeApi();
    const s = shell(f, { signedIn: JORDAN });
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Type" }));
    await flush();
    await fireEvent.input(screen.getByRole("textbox", { name: "Question" }), { target: { value: "weather zeppelin radar" } });
    await fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await flush();
    f.asks[0].d.resolve(fx<AskResponse>("ask-none-board"));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Open on board" }));
    await flush();
    expect(f.api.post).toHaveBeenCalledWith(2);
    expect(text(s.el)).toContain(THREAD.question);
    expect(f.api.ask).toHaveBeenCalledTimes(1);
  });

  it("the Board badge counts my posts with unseen answers, polled every 30 s while visible", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval"] });
    const storage = memStorage();
    markSeen(storage, 1, "2026-11-10T05:05:00+00:00");
    const posts = [p({ id: 1, latest_answer_at: "2026-11-10T05:05:00+00:00", latest_reply_at: "2026-11-10T05:05:00+00:00" })];
    const f = fakeApi({ posts, thread: { ...THREAD, latest_answer_at: "2026-11-10T05:12:00+00:00", latest_reply_at: "2026-11-10T05:12:00+00:00" } });
    const s = shell(f, { storage, signedIn: JORDAN });
    await flush();
    expect(f.api.posts).toHaveBeenCalledWith({ author_id: "4417" });
    expect(s.el.querySelector(".st-badge")).toBeNull();
    posts[0] = p({ id: 1, latest_answer_at: "2026-11-10T05:12:00+00:00", latest_reply_at: "2026-11-10T05:12:00+00:00" });
    const calls = f.api.posts.mock.calls.length;
    vi.advanceTimersByTime(30_000);
    await flush();
    expect(f.api.posts.mock.calls.length).toBe(calls + 1);
    expect(text(s.el.querySelector(".st-badge")).trim()).toBe("1");
    // hidden: no polling
    const vis = vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
    vi.advanceTimersByTime(60_000);
    await flush();
    expect(f.api.posts.mock.calls.length).toBe(calls + 1);
    vis.mockRestore();
    // opening the thread marks it seen and clears the badge
    await fireEvent.click(tab(/Board/));
    await flush();
    await fireEvent.click(screen.getByText(POST.question));
    await flush();
    expect(s.el.querySelector(".st-badge")).toBeNull();
  });
});

// --- tips -------------------------------------------------------------------------------

const TIP_HEADING = "Record a tip";
const TIP_HELPER = "Say what you'd tell a new hire. A lead checks it before it goes in the docs.";
const TIP_SAVED = "Tip saved · a lead checks it before it goes in the docs";
const tipField = () => screen.getByRole("textbox", { name: "Tip" }) as HTMLTextAreaElement;
const saveTip = () => screen.getByRole("button", { name: "Save tip" }) as HTMLButtonElement;
/** The saved tip as the server returns it: what was sent, as a tip with its author's own answer. */
const tipEcho = (req: TipRequest, over: Partial<Post> = {}): Post => ({
  ...TIP, question: req.text, vehicle: req.vehicle ?? null, job: req.job ?? null, ...over,
});

function tipConfirm(f: Fake, o: { clock?: { t: number }; vehicle?: string | null; job?: string | null } = {}) {
  let n = 0;
  const clock = o.clock ?? { t: 0 };
  const handlers = { onCancel: vi.fn(), onPosted: vi.fn(), onCommitted: vi.fn(), onSignedOut: vi.fn() };
  const recorder = fakeRecorder();
  const r = render(ConfirmPost, {
    props: {
      api: f.api, recorder, employee: JORDAN, docs: DOCS,
      draft: { kind: "tip", question: "", vehicle: o.vehicle === undefined ? "Tarn sedan" : o.vehicle, job: o.job === undefined ? "rear-brake-pads" : o.job },
      pilot: "team", lines: SCRIPT.board_questions,
      uuid: () => `tip-key-${++n}`, now: () => clock.t, ...handlers,
    },
  });
  return { ...r, ...handlers, clock, recorder, el: r.container };
}

/** From the signed-in Board feed: Record a tip. */
async function recordTip() {
  await fireEvent.click(tab(/Board/));
  await flush();
  await fireEvent.click(screen.getByRole("button", { name: "Record a tip" }));
  await flush();
}

describe("tips", () => {
  it("Record a tip from the feed saves a typed tip with the session's scope and no Ask origin", async () => {
    const f = fakeApi();
    const s = shell(f, { signedIn: JORDAN });
    await flush();
    s.session.setVehicle("Tarn sedan");
    s.session.setJob("rear-brake-pads", "Tarn sedan");
    await recordTip();
    expect(screen.getByRole("heading", { name: TIP_HEADING })).toBeTruthy();
    expect(text(s.el)).toContain(TIP_HELPER);
    expect(text(s.el)).not.toMatch(/Post to board|Your question/);
    expect(tipField().value).toBe("");
    expect(saveTip().disabled).toBe(true); // empty
    expect(screen.getByRole("button", { name: "Remove Tarn sedan" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Remove Rear brake pad replacement" })).toBeTruthy();
    const row = saveTip().closest(".st-actions")!;
    expect([...row.querySelectorAll("button")].map((b) => text(b).trim())).toEqual(["Cancel", "Save tip"]);
    await fireEvent.input(tipField(), { target: { value: "Back the rear slide pins out by hand first." } });
    await fireEvent.click(saveTip());
    await flush();
    expect(f.tips.length).toBe(1);
    expect(f.tips[0].req).toEqual({
      text: "Back the rear slide pins out by hand first.", vehicle: "Tarn sedan", job: "rear-brake-pads", idempotency_key: expect.any(String),
    });
    expect(f.api.createPost).not.toHaveBeenCalled();
    expect(f.api.ask).not.toHaveBeenCalled();
    f.tips[0].d.resolve(tipEcho(f.tips[0].req));
    await flush();
    expect(text(s.el)).toContain(TIP_SAVED);
    expect(text(s.el)).not.toContain("Posted to the board");

    // A job whose document is for every vehicle carries no vehicle; no job keeps the session's vehicle.
    s.session.setJob("shop-safety", "all vehicles");
    await fireEvent.click(tab(/Board/));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Record a tip" }));
    await flush();
    expect(screen.queryByRole("button", { name: "Remove Tarn sedan" })).toBeNull();
    await fireEvent.input(tipField(), { target: { value: "Glasses on before the grinder." } });
    await fireEvent.click(saveTip());
    await flush();
    expect(f.tips[1].req).toMatchObject({ vehicle: null, job: "shop-safety" });
    f.tips[1].d.resolve(tipEcho(f.tips[1].req));
    await flush();
    s.session.clearJob();
    await fireEvent.click(tab(/Board/));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Record a tip" }));
    await flush();
    await fireEvent.input(tipField(), { target: { value: "Label the bolts as they come off." } });
    await fireEvent.click(saveTip());
    await flush();
    expect(f.tips[2].req).toMatchObject({ vehicle: "Tarn sedan", job: null });
  });

  it("a dictated tip lands in the field and nothing is sent until Save tip", async () => {
    const f = fakeApi();
    const c = tipConfirm(f);
    await flush();
    await hold("Hold to say your tip", c.clock);
    expect(f.transcribes.length).toBe(1);
    f.transcribes[0].resolve(heard("crack the bleeder before you push the piston back"));
    await flush();
    expect(tipField().value).toBe("crack the bleeder before you push the piston back");
    expect(f.api.createTip).not.toHaveBeenCalled();
    expect(f.api.ask).not.toHaveBeenCalled();
    await fireEvent.click(saveTip());
    await flush();
    expect(f.tips[0].req).toMatchObject({ text: "crack the bleeder before you push the piston back", vehicle: "Tarn sedan", job: "rear-brake-pads" });
  });

  it("a no-speech tip dictation keeps a non-empty field and shows the too-loud prompt", async () => {
    const f = fakeApi();
    const c = tipConfirm(f);
    await flush();
    await fireEvent.input(tipField(), { target: { value: "Use the long socket on the" } });
    await hold("Hold to say your tip", c.clock);
    f.transcribes[0].resolve({ request_id: "t", heard: "", no_speech: true, timings_ms: {} });
    await flush();
    expect(tipField().value).toBe("Use the long socket on the");
    expect(text(c.el)).toContain("It's loud in here.");
    expect(saveTip().disabled).toBe(false);
    expect(f.api.createTip).not.toHaveBeenCalled();
  });

  it("Save tip is disabled while dictating", async () => {
    const f = fakeApi();
    const c = tipConfirm(f);
    await flush();
    await fireEvent.input(tipField(), { target: { value: "Something typed first" } });
    const mic = screen.getByRole("button", { name: "Hold to say your tip" });
    await fireEvent.pointerDown(mic);
    await flush();
    expect(saveTip().disabled).toBe(true); // recording
    c.clock.t += 800;
    await fireEvent.pointerUp(mic);
    await fireEvent.lostPointerCapture(mic);
    await flush();
    expect(saveTip().disabled).toBe(true); // transcribing
    await fireEvent.click(saveTip());
    expect(f.api.createTip).not.toHaveBeenCalled();
    f.transcribes[0].resolve(heard("Something said instead"));
    await flush();
    expect(saveTip().disabled).toBe(false);
  });

  it("a tip that saves after Switch person never signs the new person out or takes over the view", async () => {
    const f = fakeApi();
    const keeper = memoryKeeper();
    const s = shell(f, { signedIn: JORDAN, tipKeeper: keeper });
    await flush();
    await recordTip();
    await fireEvent.input(tipField(), { target: { value: "Jordan's tip" } });
    await fireEvent.click(saveTip());
    await flush();
    await signInAs(DANA, true);
    // Dana starts her own tip; then Jordan's save lands. Her draft, her screen and her kept text stay.
    await fireEvent.click(screen.getByRole("button", { name: "Record a tip" }));
    await flush();
    await fireEvent.input(tipField(), { target: { value: "Dana's tip" } });
    await flush();
    f.tips[0].d.resolve(tipEcho(f.tips[0].req));
    await flush();
    expect(s.session.get().employee).toEqual(DANA);
    expect(text(s.el)).not.toContain(TIP_SAVED);
    expect(tipField().value).toBe("Dana's tip");
    expect(keeper.get()?.text).toBe("Dana's tip");
    // Dana's save, refused as signed out after Switch person to Jordan, leaves Jordan signed in.
    await fireEvent.click(saveTip());
    await flush();
    await signInAs(JORDAN, true);
    f.tips[1].d.reject(new ApiError("unauthorized", "Sign in as a person on the roster.", 401));
    await flush();
    expect(s.session.get().employee).toEqual(JORDAN);
    expect(screen.getByRole("button", { name: "Switch person" }).getAttribute("title")).toBe("Signed in as Jordan R.");
    expect(screen.getByRole("group", { name: "Filters" })).toBeTruthy();
  });

  it("a thread that fails to load says question or tip, as the card that opened it was", async () => {
    const f = fakeApi({ posts: [TIP, p({ id: 3, question: "Answered one", status: "answered", answer_count: 1 })] });
    f.api.post.mockRejectedValue(new ApiError("internal_error", "Could not reach the ShopTalk backend.", 0));
    shell(f, { signedIn: JORDAN });
    await flush();
    await fireEvent.click(tab(/Board/));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Answered" }));
    await flush();
    await fireEvent.click(screen.getByText(TIP.question));
    await flush();
    expect(screen.getByText("Couldn't load this tip.")).toBeTruthy();
    expect(screen.queryByText("Couldn't load this question.")).toBeNull();
    await fireEvent.click(screen.getByRole("button", { name: "‹ Board" }));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Answered" }));
    await flush();
    await fireEvent.click(screen.getByText("Answered one"));
    await flush();
    expect(screen.getByText("Couldn't load this question.")).toBeTruthy();
  });

  it("Posted for a tip offers View tip, which opens the thread", async () => {
    const f = fakeApi({ thread: { ...THREAD, ...TIP, answers: [{ ...THREAD.answers[0], author: TIP.author, text: TIP.question, approved: false }], approval: null, notes: [] } });
    const s = shell(f, { signedIn: JORDAN });
    await flush();
    await recordTip();
    await fireEvent.input(tipField(), { target: { value: TIP.question } });
    await fireEvent.click(saveTip());
    await flush();
    f.tips[0].d.resolve(TIP);
    await flush();
    expect(text(s.el)).toContain(TIP_SAVED);
    expect(text(s.el)).toContain(TIP.question);
    expect(text(s.el)).not.toMatch(/Severity|couldn't rate/i); // a tip has no severity call
    expect(s.el.querySelector(".posted .q")!.classList.contains("st-user-text")).toBe(true);
    const row = s.el.querySelector(".posted .st-actions")!;
    expect([...row.querySelectorAll("button")].map((b) => text(b).trim())).toEqual(["View tip", "Back to job"]);
    await fireEvent.click(screen.getByRole("button", { name: "View tip" }));
    await flush();
    expect(f.api.post).toHaveBeenLastCalledWith(TIP.id);
    expect(screen.getByRole("heading", { name: TIP.question })).toBeTruthy();
  });

  it("Back to job on a tip from a Docs outline returns to that outline; from the feed, to Ask", async () => {
    const f = fakeApi();
    const s = shell(f, { signedIn: JORDAN });
    await flush();
    const fromOutline = async () => {
      await fireEvent.click(tab(/Docs/));
      await flush();
      await fireEvent.click(screen.getByText("Brakes"));
      await flush();
      await fireEvent.click(screen.getByText("Rear brake pad replacement"));
      await flush();
      await fireEvent.click(screen.getByRole("button", { name: "Record a tip for this job" }));
      await flush();
    };
    await fromOutline();
    await fireEvent.input(tipField(), { target: { value: "From the outline" } });
    await fireEvent.click(saveTip());
    await flush();
    expect(f.tips[0].req.job).toBe("front-brake-pads");
    f.tips[0].d.resolve(tipEcho(f.tips[0].req));
    await flush();
    expect(text(s.el)).toContain(TIP_SAVED);
    f.api.doc.mockClear();
    await fireEvent.click(screen.getByRole("button", { name: "Back to job" }));
    await flush();
    expect(tab(/Docs/).getAttribute("aria-selected")).toBe("true");
    // The fake serves one document, so the outline the tip came from is front-brake-pads.
    expect(f.api.doc).toHaveBeenLastCalledWith("front-brake-pads");
    expect(screen.getByRole("heading", { name: "Front brake pad replacement" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Record a tip for this job" })).toBeTruthy();

    // Saved while the Board tab is closed: shown saved on return, and Back to job still goes back.
    await fromOutline();
    await fireEvent.input(tipField(), { target: { value: "Saved off screen" } });
    await fireEvent.click(saveTip());
    await flush();
    await fireEvent.click(tab(/Ask/));
    await flush();
    f.tips[1].d.resolve(tipEcho(f.tips[1].req));
    await flush();
    await fireEvent.click(tab(/Board/));
    await flush();
    f.api.doc.mockClear();
    await fireEvent.click(screen.getByRole("button", { name: "Back to job" }));
    await flush();
    expect(tab(/Docs/).getAttribute("aria-selected")).toBe("true");
    // The fake serves one document, so the outline the tip came from is front-brake-pads.
    expect(f.api.doc).toHaveBeenLastCalledWith("front-brake-pads");
    expect(screen.getByRole("heading", { name: "Front brake pad replacement" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Record a tip for this job" })).toBeTruthy();

    // A feed-started tip keeps today's behaviour: Back to job opens Ask.
    await recordTip();
    await fireEvent.input(tipField(), { target: { value: "From the feed" } });
    await fireEvent.click(saveTip());
    await flush();
    f.tips[2].d.resolve(tipEcho(f.tips[2].req));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Back to job" }));
    await flush();
    expect(tab(/Ask/).getAttribute("aria-selected")).toBe("true");
  });

  it("Cancel on a tip returns to the feed", async () => {
    const f = fakeApi();
    shell(f, { signedIn: JORDAN });
    await flush();
    await recordTip();
    await fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await flush();
    expect(tab(/Board/).getAttribute("aria-selected")).toBe("true");
    expect(screen.getByRole("group", { name: "Filters" })).toBeTruthy();
    // From a job's page in Docs too: Cancel lands on the Board feed, not back in Docs.
    await fireEvent.click(tab(/Docs/));
    await flush();
    await fireEvent.click(screen.getByText("Brakes"));
    await flush();
    await fireEvent.click(screen.getByText("Rear brake pad replacement"));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Record a tip for this job" }));
    await flush();
    expect(tab(/Board/).getAttribute("aria-selected")).toBe("true");
    expect(screen.getByRole("heading", { name: TIP_HEADING })).toBeTruthy();
    await fireEvent.click(screen.getByRole("button", { name: "‹ Cancel" }));
    await flush();
    expect(tab(/Board/).getAttribute("aria-selected")).toBe("true");
    expect(screen.getByRole("group", { name: "Filters" })).toBeTruthy();
    expect(f.api.createTip).not.toHaveBeenCalled();
  });

  it("a typed tip survives a tab change and returns; Cancel and Switch person clear it", async () => {
    // The keeper is watched directly: Record a tip always starts a fresh draft, so an empty field
    // after it can't show that a clear happened.
    const f = fakeApi();
    const keeper = memoryKeeper();
    const s = shell(f, { signedIn: JORDAN, tipKeeper: keeper });
    await flush();
    s.session.setVehicle("Tarn sedan");
    await recordTip();
    await fireEvent.input(tipField(), { target: { value: "Half a tip about the slide" } });
    await fireEvent.click(screen.getByRole("button", { name: "Remove Tarn sedan" }));
    await fireEvent.click(tab(/Ask/));
    await flush();
    expect(keeper.get()).toMatchObject({ text: "Half a tip about the slide", vehicle: null });
    await fireEvent.click(tab(/Docs/));
    await flush();
    await fireEvent.click(tab(/Board/));
    await flush();
    expect(tipField().value).toBe("Half a tip about the slide");
    expect(screen.queryByRole("button", { name: "Remove Tarn sedan" })).toBeNull(); // the removed tag stays removed
    // Cancel clears it.
    await fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await flush();
    expect(keeper.get()).toBeNull();
    // Save clears it.
    await fireEvent.click(screen.getByRole("button", { name: "Record a tip" }));
    await flush();
    await fireEvent.input(tipField(), { target: { value: "A saved tip" } });
    await fireEvent.click(saveTip());
    await flush();
    expect(keeper.get()?.text).toBe("A saved tip");
    f.tips[0].d.resolve(tipEcho(f.tips[0].req));
    await flush();
    expect(keeper.get()).toBeNull();
    // Switch person clears it.
    await fireEvent.click(tab(/Board/));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Record a tip" }));
    await flush();
    await fireEvent.input(tipField(), { target: { value: "Jordan's unsent tip" } });
    await flush();
    expect(keeper.get()?.text).toBe("Jordan's unsent tip");
    await fireEvent.click(screen.getByRole("button", { name: "Switch person" }));
    await flush();
    expect(keeper.get()).toBeNull();
    expect(f.tips.length).toBe(1);
  });

  it("a tip refused as signed out for the person still signed in never reaches the next person", async () => {
    // Board's sign-out leaves the view on the same draft, so the next person's composer remounts on
    // it; only the shell's clear on a change of person keeps Jordan's text from Dana.
    const f = fakeApi();
    const keeper = memoryKeeper();
    const s = shell(f, { signedIn: JORDAN, tipKeeper: keeper });
    await flush();
    await recordTip();
    await fireEvent.input(tipField(), { target: { value: "Jordan's private tip" } });
    await fireEvent.click(saveTip());
    await flush();
    f.tips[0].d.reject(new ApiError("unauthorized", "Sign in as a person on the roster.", 401));
    await flush();
    expect(s.session.get().employee).toBeNull();
    expect(keeper.get()).toBeNull();
    await signInAs(DANA);
    expect(s.session.get().employee).toEqual(DANA);
    expect(tipField().value).toBe("");
    expect(text(s.el)).not.toContain("Jordan's private tip");
  });

  it("a kept tip resumes only on its own draft", async () => {
    const f = fakeApi();
    const keeper = memoryKeeper();
    shell(f, { signedIn: JORDAN, tipKeeper: keeper });
    await flush();
    await recordTip();
    await fireEvent.input(tipField(), { target: { value: "mine" } });
    await fireEvent.click(tab(/Ask/));
    await flush();
    const own = keeper.get()!;
    keeper.set({ ...own, draft: { kind: "tip", question: "", vehicle: null, job: null }, text: "someone else's" });
    await fireEvent.click(tab(/Board/));
    await flush();
    expect(tipField().value).toBe("");
  });

  it("a tip saved while the Board tab is closed shows as saved on return, so it can't be saved twice", async () => {
    const f = fakeApi();
    const s = shell(f, { signedIn: JORDAN });
    await flush();
    await recordTip();
    await fireEvent.input(tipField(), { target: { value: "Saved off screen" } });
    await fireEvent.click(saveTip());
    await flush();
    await fireEvent.click(tab(/Ask/));
    await flush();
    f.tips[0].d.resolve(tipEcho(f.tips[0].req));
    await flush();
    await fireEvent.click(tab(/Board/));
    await flush();
    expect(text(s.el)).toContain(TIP_SAVED);
    expect(screen.queryByRole("button", { name: "Save tip" })).toBeNull();
    expect(f.tips.length).toBe(1);
  });

  it("a tip shows the Tip tag in the feed and thread, and a lead can approve it", async () => {
    const f = fakeApi({ posts: [TIP, p({ id: 3, question: "Answered one", status: "answered", answer_count: 1 })] });
    const r = render(BoardFeed, { props: { api: f.api, employee: JORDAN, vehicles: [], systems: [], now: () => NOW, onOpen: vi.fn() } });
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Answered" }));
    await flush();
    const cards = [...r.container.querySelectorAll(".st-card")];
    const tags = (c: Element) => [...c.querySelectorAll(".st-tag")].map((t) => text(t).trim());
    // A tip is unrated: its stored "high" is never shown as a risk judgement nobody made.
    expect(TIP.severity).toBe("high");
    expect(tags(cards[0])).toEqual(["Tip", "Not rated"]);
    expect(tags(cards[1])).toEqual(["High"]); // a question has no Tip tag and keeps its severity
    for (const tag of cards[0].querySelectorAll(".st-tag")) {
      expect(tag.classList.contains("is-high") || tag.classList.contains("is-level")).toBe(false); // neutral
    }
    expect(cards[0].querySelector(".st-tag.is-unrated")).toBeTruthy();
    // People's own words wrap anywhere, so a long unbroken token can't widen the page.
    for (const c of cards) expect(c.querySelector(".st-card-q")!.classList.contains("st-user-text")).toBe(true);
    cleanup();

    const own: Answer = { ...THREAD.answers[0], id: 21, author: TIP.author, text: TIP.question, approved: false, votes: 0 };
    const g = fakeApi({ thread: { ...THREAD, ...TIP, answers: [own], approval: null, notes: [] } });
    const t = threadView(g, { employee: DANA });
    await flush();
    expect([...t.el.querySelectorAll(".tags .st-tag")].map((x) => text(x).trim())).toEqual(["Tip", "Not rated"]);
    expect(t.el.querySelector(".tags .st-tag.is-tip")).toBeTruthy();
    expect(t.el.querySelector(".is-high, .is-caution")).toBeNull();
    expect(text(t.el)).not.toMatch(/High severity/);
    expect(text(t.el)).toContain("Board answers are coworkers' notes and are shown here only. ShopTalk doesn't use them in Ask.");
    expect(t.el.querySelector("h2.qd")!.classList.contains("st-user-text")).toBe(true);
    expect(answersIn(t.el)[0].querySelector(".text")!.classList.contains("st-user-text")).toBe(true);
    expect(screen.getAllByText("Simulated roles").length).toBeGreaterThan(0);
    const card = answersIn(t.el)[0];
    expect(text(card)).toContain("Jordan R. · Technician");
    await fireEvent.click(within(card as HTMLElement).getByRole("button", { name: "Approve" }));
    await flush();
    expect(g.api.approve).toHaveBeenCalledWith(21);
  });

  it("a saved tip never marks an Ask answer as posted", async () => {
    const f = fakeApi();
    const s = shell(f, { signedIn: JORDAN });
    await flush();
    await askMiss(f, 0, "rear wheel bearing nut torque");
    await recordTip();
    await fireEvent.input(tipField(), { target: { value: "rear wheel bearing nut torque" } });
    await fireEvent.click(saveTip());
    await flush();
    f.tips[0].d.resolve(tipEcho(f.tips[0].req));
    await flush();
    expect(s.session.get().history[0].posted).toBeNull();
    expect(s.session.get().posted).toEqual({});
    // Even a post from Ask's Post to board that comes back as a tip sets no pointer.
    await fireEvent.click(tab(/Ask/));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Post to board" }));
    await flush();
    await fireEvent.click(postButton());
    await flush();
    f.creates[0].d.resolve({ ...echo(f.creates[0].req), kind: "tip" });
    await flush();
    expect(s.session.get().history[0].posted).toBeNull();
    expect(s.session.get().posted).toEqual({});
  });

  it("the badge ignores a lone self-answer and lights for a later peer reply", () => {
    // Saved at 05:04 with the author's own answer, no view in between.
    const lone = p({ ...TIP, latest_answer_at: "2026-11-10T05:04:00+00:00", latest_reply_at: null });
    expect(unseenCount([lone], {})).toBe(0);
    const replied = p({ ...TIP, answer_count: 2, latest_answer_at: "2026-11-10T05:09:00+00:00", latest_reply_at: "2026-11-10T05:09:00+00:00" });
    expect(unseenCount([replied], {})).toBe(1);
    // A question I answered myself after a peer's reply I've seen: no new reply, no badge.
    const storage = memStorage();
    markSeen(storage, POST.id, "2026-11-10T05:06:00+00:00");
    const selfLater = p({ id: POST.id, latest_answer_at: "2026-11-10T05:12:00+00:00", latest_reply_at: "2026-11-10T05:06:00+00:00" });
    expect(unseenCount([selfLater], readSeen(storage))).toBe(0);
  });

  it("session mode has no Record a tip", async () => {
    const f = fakeApi({ mode: "session" });
    const s = shell(f, { signedIn: JORDAN });
    await flush();
    await fireEvent.click(tab(/Board/));
    await flush();
    expect(screen.getByRole("group", { name: "Filters" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Record a tip" })).toBeNull();
    await fireEvent.click(tab(/Docs/));
    await flush();
    await fireEvent.click(screen.getByText("Brakes"));
    await flush();
    await fireEvent.click(screen.getByText("Rear brake pad replacement"));
    await flush();
    expect(screen.getByRole("button", { name: "Post to board" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Record a tip for this job" })).toBeNull();
    expect(text(s.el)).not.toContain("Record a tip");
    expect(f.api.createTip).not.toHaveBeenCalled();
  });
});
