import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/svelte";
import { tick } from "svelte";
import SignIn from "./SignIn.svelte";
import ComposeSheet from "../app/ComposeSheet.svelte";
import { SEEN_KEY, markSeen, noteTargets, readSeen, sameAsAsked, sortAnswers, unseenCount } from "./board";
import { ApiError } from "../lib/api";
import type { Answer, DocSummary, Employee, Post, RosterResponse, ScriptResponse, Thread, WebTranscriptionResponse } from "../lib/types";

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
const ROSTER = fx<RosterResponse>("roster");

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

function fakeApi() {
  const transcribes: Deferred<WebTranscriptionResponse>[] = [];
  const api = {
    script: vi.fn(async () => SCRIPT),
    signin: vi.fn(async (id: string) => {
      if (id === JORDAN.id) return JORDAN;
      if (id === DANA.id) return DANA;
      throw new ApiError("unauthorized", "That ID is not on the roster.", 401);
    }),
    signout: vi.fn(),
    setEmployee: vi.fn(),
    roster: vi.fn(async () => ROSTER),
    answer: vi.fn(async (_id: number, t: string): Promise<Answer> => ({ ...fx<Answer>("answer"), id: 99, text: t })),
    transcribe: vi.fn((_id: string, _wav: Blob) => {
      const d = deferred<WebTranscriptionResponse>();
      transcribes.push(d);
      return d.promise;
    }),
    cancel: vi.fn(async (id: string) => ({ request_id: id, cancelled: false })),
  };
  return { api, transcribes };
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

/** The page goes hidden (another browser tab), as AskScreen's own test does. */
async function hidePage() {
  const vis = vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
  document.dispatchEvent(new Event("visibilitychange"));
  await flush();
  vis.mockRestore();
}

// --- the answer composer -----------------------------------------------------------------

function compose(f: Fake, o: { mode?: "team" | "session"; post?: Post } = {}) {
  let n = 0;
  const clock = { t: 0 };
  const recorder = fakeRecorder();
  const handlers = { onDone: vi.fn(), onCancel: vi.fn() };
  const r = render(ComposeSheet, {
    props: { api: f.api, recorder, post: o.post ?? POST, mode: o.mode ?? "team", now: () => clock.t, uuid: () => `c-${++n}`, ...handlers },
  });
  return { ...r, ...handlers, clock, recorder, el: r.container };
}
const MIC = "Hold to say your answer";

describe("compose", () => {
  it("shows whose question it is; a typed answer is sent and handed back", async () => {
    const f = fakeApi();
    const c = compose(f);
    expect(text(c.el)).toContain(`Answering ${POST.author.name}`);
    expect(text(c.el)).toContain(POST.question);
    const send = screen.getByRole("button", { name: "Send answer" }) as HTMLButtonElement;
    expect(send.disabled).toBe(true);
    await fireEvent.input(screen.getByRole("textbox", { name: "Your answer" }), { target: { value: "  58 ft-lb, then stake it.  " } });
    await fireEvent.click(send);
    await flush();
    expect(f.api.answer).toHaveBeenCalledWith(POST.id, "58 ft-lb, then stake it.");
    expect(c.onDone.mock.calls[0][0]).toMatchObject({ id: 99, text: "58 ft-lb, then stake it." });
  });

  it("the mic transcribes only: what was heard fills the answer, and nothing is sent", async () => {
    const f = fakeApi();
    const c = compose(f);
    await hold(MIC, c.clock);
    expect(f.api.transcribe).toHaveBeenCalledTimes(1);
    f.transcribes[0].resolve(heard("torque it to 58"));
    await flush();
    expect((screen.getByRole("textbox", { name: "Your answer" }) as HTMLTextAreaElement).value).toBe("torque it to 58");
    expect(f.api.answer).not.toHaveBeenCalled();
  });

  it("a refused or failed answer keeps the draft and says why", async () => {
    for (const [err, line] of [
      [new ApiError("invalid_input", "x", 404), "That question was taken back."],
      [new Error("down"), "Couldn't send your answer. Try again."],
    ] as const) {
      const f = fakeApi();
      f.api.answer.mockRejectedValueOnce(err);
      const c = compose(f);
      await fireEvent.input(screen.getByRole("textbox", { name: "Your answer" }), { target: { value: "58 ft-lb" } });
      await fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
      await flush();
      expect(screen.getByRole("alert").textContent).toBe(line);
      expect(c.onDone).not.toHaveBeenCalled();
      expect((screen.getByRole("textbox", { name: "Your answer" }) as HTMLTextAreaElement).value).toBe("58 ft-lb");
      cleanup();
    }
  });

  it("session mode offers the scripted replies instead of a text box", async () => {
    const f = fakeApi();
    compose(f, { mode: "session" });
    await flush();
    expect(screen.queryByRole("textbox", { name: "Your answer" })).toBeNull();
    const group = screen.getByRole("group", { name: "Scripted replies" });
    const first = within(group).getAllByRole("button")[0];
    await fireEvent.click(first);
    await fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
    await flush();
    expect(f.api.answer).toHaveBeenCalledWith(POST.id, SCRIPT.board_replies[0].text);
  });

  it("Cancel goes back without sending", async () => {
    const f = fakeApi();
    const c = compose(f);
    await fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(c.onCancel).toHaveBeenCalledTimes(1);
    expect(f.api.answer).not.toHaveBeenCalled();
  });
});

describe("board voice interruptions", () => {
  it("a tap-latched recording is cancelled when the page is hidden; nothing is transcribed", async () => {
    const f = fakeApi();
    const v = compose(f);
    await flush();
    const button = screen.getByRole("button", { name: MIC });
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
});

// --- board rules ----------------------------------------------------------------------------

const p = (over: Partial<Post>): Post => ({ ...POST, ...over });
const brakesPost = (over: Partial<Post> = {}): Post => ({ ...POST, vehicle: "Tarn sedan", system: "Brakes", job: null, ...over });

describe("answers", () => {
  it("a lead's approved answer comes first, then by votes", () => {
    expect(THREAD.answers.map((a) => [a.id, a.approved, a.votes])).toEqual([[2, true, 0], [1, false, 1]]);
    expect(sortAnswers(THREAD.answers).map((a) => a.id)).toEqual([2, 1]);
    const unapproved = THREAD.answers.map((a) => ({ ...a, approved: false }));
    expect(sortAnswers(unapproved).map((a) => a.id)).toEqual([1, 2]);
  });
});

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
});

// --- sign-in ---------------------------------------------------------------------------

describe("sign-in", () => {
  it("roles_simulated_notice: a typed ID is looked up and confirmed before Continue", async () => {
    const f = fakeApi();
    const onSignedIn = vi.fn();
    const r = render(SignIn, { props: { api: f.api, onSignedIn } });
    expect(text(r.container)).toContain("Roles are simulated for this pilot.");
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
    expect(text(r.container)).toContain("Technician, Bay 3");
    await fireEvent.click(screen.getByRole("button", { name: "Not you?" }));
    expect(f.api.signout).toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Continue" })).toBeNull();
    await fireEvent.click(screen.getByRole("button", { name: "Look up" }));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(f.api.setEmployee).toHaveBeenCalledWith("4417");
    expect(onSignedIn).toHaveBeenCalledWith(JORDAN);
  });

  it("lists the people on the fictional roster; tapping one signs them in", async () => {
    const f = fakeApi();
    const onSignedIn = vi.fn();
    render(SignIn, { props: { api: f.api, onSignedIn } });
    await flush();
    const list = screen.getByRole("group", { name: "People on the roster" });
    const people = within(list).getAllByRole("button").map((b) => text(b).replace(/\s+/g, " ").trim());
    expect(people).toEqual(ROSTER.roster.map((e) => `${e.name} ${e.role === "lead" ? "Lead" : "Technician"}, ${e.bay}, ID ${e.id}`));
    await fireEvent.click(within(list).getByRole("button", { name: /Dana M\./ }));
    await flush();
    expect(f.api.signin).toHaveBeenCalledWith("5120");
    expect(onSignedIn).toHaveBeenCalledWith(DANA);
  });

  it("a lookup that resolves after an ID edit never signs anyone in", async () => {
    const f = fakeApi();
    const d = deferred<Employee>();
    f.api.signin.mockReturnValueOnce(d.promise);
    const onSignedIn = vi.fn();
    render(SignIn, { props: { api: f.api, onSignedIn } });
    const id = screen.getByRole("textbox", { name: "Employee ID" });
    await fireEvent.input(id, { target: { value: "4417" } });
    await fireEvent.click(screen.getByRole("button", { name: "Look up" }));
    await fireEvent.input(id, { target: { value: "441" } });
    d.resolve(JORDAN);
    await flush();
    expect(screen.queryByRole("button", { name: "Continue" })).toBeNull();
    expect(onSignedIn).not.toHaveBeenCalled();
  });
});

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
