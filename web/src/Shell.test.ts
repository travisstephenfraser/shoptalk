// The app shell after the Ask / Answer / Approve prototype: header, tabs, sheets and the toast with
// Undo, over a fake API. Each screen's own rules are tested next to it; this file tests the flows
// that cross screens.
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/svelte";
import { tick } from "svelte";
import Shell from "./Shell.svelte";
import type { ShellApi } from "./shell";
import { ApiError } from "./lib/api";
import { createSession, EMPLOYEE_KEY } from "./lib/session";
import type {
  ActivityEntry, Answer, AskRequest, AskResponse, DocSummary, Employee, Post, RosterResponse, Thread,
} from "./lib/types";

const FIXTURES = import.meta.glob("../../tests/fixtures/web/*.json", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
const fx = <T>(name: string): T => JSON.parse(FIXTURES[`../../tests/fixtures/web/${name}.json`]);

afterEach(cleanup);

async function flush() {
  for (let i = 0; i < 12; i++) {
    await Promise.resolve();
    await tick();
  }
}
const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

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
const CHRIS: Employee = { id: "3301", name: "Chris P.", role: "technician", bay: "Bay 2" };
const DOCS = fx<{ documents: DocSummary[] }>("docs").documents;
const POST = fx<Post>("post");
const THREAD = fx<Thread>("thread");
const ROSTER = fx<RosterResponse>("roster");
const author = (e: Employee) => ({ id: e.id, name: e.name, role: e.role });

/** Chris's question, answered by Jordan and waiting for a lead. */
const answeredPost = (over: Partial<Post> = {}): Post => ({
  ...POST, id: 7, question: "Rear hub nut torque on the Tarn?", author: author(CHRIS), status: "answered", answer_count: 1,
  vehicle: "Tarn sedan", system: "Brakes", job: "front-brake-pads", ...over,
});
const answerOn = (post: Post): Answer => ({ ...THREAD.answers[1], id: 31, post_id: post.id, text: "58 ft-lb, then stake it.", approved: false, votes: 0, author: author(JORDAN) });
const threadOf = (post: Post): Thread => ({ ...THREAD, ...post, approval: null, answers: [answerOn(post)] });

function fakeApi(o: { posts?: Post[]; mode?: "team" | "session" } = {}) {
  const asks: { req: AskRequest; resolve: (r: AskResponse) => void }[] = [];
  let posts = o.posts ?? [];
  let activity: ActivityEntry[] = [];
  const api = {
    mode: vi.fn(async () => ({ mode: o.mode ?? ("team" as const) })),
    vehicles: vi.fn(async () => fx("vehicles")),
    vocabulary: vi.fn(async () => fx("vocabulary")),
    script: vi.fn(async () => fx("script")),
    docs: vi.fn(async () => ({ documents: DOCS })),
    doc: vi.fn(async () => fx("doc")),
    search: vi.fn(async () => fx("search")),
    docHistory: vi.fn(async (doc: string) => ({ doc, versions: [] })),
    restore: vi.fn(),
    roster: vi.fn(async () => ROSTER),
    signin: vi.fn(async (id: string) => {
      const e = [JORDAN, DANA, CHRIS].find((x) => x.id === id);
      if (!e) throw new ApiError("unauthorized", "no", 401);
      return e;
    }),
    setEmployee: vi.fn(),
    signout: vi.fn(),
    posts: vi.fn(async () => ({ posts })),
    post: vi.fn(async (id: number) => {
      const p = posts.find((x) => x.id === id);
      if (!p) throw new ApiError("invalid_input", "gone", 404);
      return threadOf(p);
    }),
    createTip: vi.fn(async (req: { text: string; vehicle: string | null; job: string | null }) => {
      const p: Post = { ...POST, id: 41, kind: "tip", question: req.text, vehicle: req.vehicle, job: req.job, author: author(JORDAN), status: "answered", answer_count: 1 };
      posts = [...posts, p];
      activity = [{ ...entry("tip"), id: 950, post_id: 41 }, ...activity];
      return p;
    }),
    createPost: vi.fn(async (req: { question: string; vehicle: string | null; job: string | null }) => {
      const p: Post = { ...POST, id: 40, question: req.question, vehicle: req.vehicle, job: req.job, author: author(JORDAN) };
      posts = [...posts, p];
      activity = [{ ...entry("question"), id: 900, post_id: 40 }, ...activity];
      return p;
    }),
    answer: vi.fn(async (id: number, text: string): Promise<Answer> => ({ ...answerOn(posts.find((p) => p.id === id)!), id: 77, text })),
    approve: vi.fn(async (id: number) => ({ ...fx<object>("approve"), answer_id: id })),
    reject: vi.fn(async (id: number) => ({ answer_id: id, rejected: true })),
    addNote: vi.fn(async () => fx("note")),
    removeNote: vi.fn(),
    activity: vi.fn(async () => ({ entries: activity })),
    undo: vi.fn(async (id: number) => ({ ...entry("undo"), undo_of: id })),
    ask: vi.fn((req: AskRequest) => new Promise<AskResponse>((resolve) => asks.push({ req, resolve }))),
    transcribe: vi.fn(),
    cancel: vi.fn(async (id: string) => ({ request_id: id, cancelled: false })),
  };
  return { api, asks, setPosts: (p: Post[]) => (posts = p), setActivity: (a: ActivityEntry[]) => (activity = a) };
}
type Fake = ReturnType<typeof fakeApi>;

function entry(kind: ActivityEntry["kind"], over: Partial<ActivityEntry> = {}): ActivityEntry {
  return {
    id: 1, kind, created_at: "2026-11-10T05:00:00+00:00", post_id: null, answer_id: null, note_id: null, doc: null,
    question: null, status: null, text: null, edited: false, undone: false, undo_of: null, undoable: true, blocked: null, ...over,
  };
}

async function mount(f: Fake, signedIn: Employee | null = null) {
  const storage = memStorage();
  if (signedIn) storage.setItem(EMPLOYEE_KEY, JSON.stringify(signedIn));
  const session = createSession(storage);
  session.setVehicle("Tarn sedan");
  const recorder = { start: vi.fn(async () => {}), stop: vi.fn(async () => new Blob()), discard: vi.fn() };
  let n = 0;
  const r = render(Shell, {
    props: { api: f.api as unknown as ShellApi, recorder, session, storage, now: () => 0, clockNow: () => Date.parse("2026-11-10T06:00:00+00:00"), uuid: () => `u-${++n}`, pollMs: 1e9 },
  });
  await flush();
  return { ...r, session, storage, el: r.container };
}
const tabs = () => within(screen.getByRole("navigation", { name: "Sections" })).getAllByRole("button").map((b) => b.textContent!.trim());
const tabButton = (name: RegExp) => within(screen.getByRole("navigation", { name: "Sections" })).getByRole("button", { name });
const toast = () => document.querySelector(".toast")?.textContent ?? "";

/** Type a question the documents miss; the answer is the miss card. */
async function askMiss(f: Fake, q: string) {
  await fireEvent.click(screen.getByRole("button", { name: "Type instead" }));
  await flush();
  await fireEvent.input(screen.getByRole("textbox"), { target: { value: q } });
  await fireEvent.click(screen.getByRole("button", { name: "Send" }));
  await flush();
  const a = f.asks.at(-1)!;
  a.resolve({ ...fx<AskResponse>("ask-none-board"), request_id: a.req.request_id, heard: q, board: null });
  await flush();
}

describe("header and tabs", () => {
  it("signed out: Docs and Sign in in the header; Ask and Answer, no Approve", async () => {
    await mount(fakeApi());
    expect(screen.getByRole("button", { name: "Docs" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Sign in" })).toBeTruthy();
    expect(tabs()).toEqual(["Ask", "Answer"]);
  });

  it("a remembered lead is signed in to the API again, and gets Approve with the queue count", async () => {
    const f = fakeApi({ posts: [answeredPost()] });
    await mount(f, DANA);
    expect(f.api.signin).toHaveBeenCalledWith(DANA.id);
    expect(f.api.setEmployee).toHaveBeenCalledWith(DANA.id);
    expect(screen.getByRole("button", { name: "Dana M., your activity" }).textContent).toBe("DM");
    expect(tabs()).toEqual(["Ask", "Answer", "Approve1"]);
  });

  it("a remembered person the roster no longer knows is signed out", async () => {
    const f = fakeApi();
    const s = await mount(f, { ...JORDAN, id: "0000" });
    expect(f.api.signout).toHaveBeenCalled();
    expect(s.session.get().employee).toBeNull();
    expect(screen.getByRole("button", { name: "Sign in" })).toBeTruthy();
  });

  it("the Answer tab counts coworkers' open questions, not my own", async () => {
    const mine = { ...POST, id: 2, author: author(JORDAN) };
    const theirs = { ...POST, id: 3, author: author(CHRIS), question: "Which coolant for the Larch?" };
    await mount(fakeApi({ posts: [mine, theirs] }), JORDAN);
    expect(tabs()).toEqual(["Ask", "Answer1"]);
  });

  it("Docs opens the library as a sheet, and the screen behind it is inert", async () => {
    const s = await mount(fakeApi());
    await fireEvent.click(screen.getByRole("button", { name: "Docs" }));
    await flush();
    // Svelte sets inert as a property; jsdom does not reflect it to the attribute.
    const inert = (el: Element) => (el as HTMLElement & { inert?: boolean }).inert === true || el.hasAttribute("inert");
    expect(inert(s.el.querySelector("header")!)).toBe(true);
    expect(inert(s.el.querySelector("nav")!)).toBe(true);
    expect(s.el.textContent).toContain(DOCS[0].title);
  });
});

describe("Ask: send a question to the shop", () => {
  it("asks who you are first, then sends the question and offers Undo", async () => {
    const f = fakeApi();
    const s = await mount(f);
    await askMiss(f, "rear wheel bearing nut torque");
    await fireEvent.click(screen.getByRole("button", { name: "Send to the shop" }));
    await flush();
    expect(f.api.createPost).not.toHaveBeenCalled();
    await fireEvent.click(within(screen.getByRole("group", { name: "People on the roster" })).getByRole("button", { name: /Jordan R\./ }));
    await flush();
    expect(f.api.createPost).toHaveBeenCalledTimes(1);
    expect(f.api.createPost.mock.calls[0][0]).toMatchObject({ question: "rear wheel bearing nut torque", vehicle: "Tarn sedan" });
    expect(s.session.get().history[0].posted?.post_id).toBe(40);
    expect(toast()).toContain("Sent to the shop.");

    await fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    await flush();
    expect(f.api.undo).toHaveBeenCalledWith(900);
    expect(s.session.get().history[0].posted ?? null).toBeNull();
    expect(toast()).toContain("Undone.");
  });

  it("an edited question is sent as edited", async () => {
    const f = fakeApi();
    await mount(f, JORDAN);
    await askMiss(f, "rear wheel bearing nut torque");
    await fireEvent.click(screen.getByLabelText("Edit your question"));
    await fireEvent.input(screen.getByLabelText("Your question"), { target: { value: "rear hub nut torque, Tarn" } });
    await fireEvent.click(screen.getByLabelText("Done editing"));
    await fireEvent.click(screen.getByRole("button", { name: "Send to the shop" }));
    await flush();
    expect(f.api.createPost.mock.calls[0][0]).toMatchObject({ question: "rear hub nut torque, Tarn" });
  });

  it("a failed send says so and keeps the card", async () => {
    const f = fakeApi();
    f.api.createPost.mockRejectedValueOnce(new Error("down"));
    await mount(f, JORDAN);
    await askMiss(f, "rear wheel bearing nut torque");
    await fireEvent.click(screen.getByRole("button", { name: "Send to the shop" }));
    await flush();
    expect(toast()).toContain("Couldn't send it. Try again.");
    expect(screen.getByRole("button", { name: "Send to the shop" })).toBeTruthy();
  });
});

describe("Answer", () => {
  it("Answer opens the composer; a sent answer closes it and offers Undo", async () => {
    const theirs = { ...POST, id: 3, author: author(CHRIS), question: "Which coolant for the Larch?" };
    const f = fakeApi({ posts: [theirs] });
    f.setActivity([entry("answer", { id: 501, answer_id: 77, post_id: 3 })]);
    await mount(f, JORDAN);
    await fireEvent.click(tabButton(/Answer/));
    await flush();
    expect(screen.getByText("Which coolant for the Larch?")).toBeTruthy();
    await fireEvent.click(screen.getByRole("button", { name: "Answer" }));
    await flush();
    expect(screen.getByText("Answering Chris P.")).toBeTruthy();
    await fireEvent.input(screen.getByRole("textbox", { name: "Your answer" }), { target: { value: "The pink long-life one." } });
    await fireEvent.click(screen.getByRole("button", { name: "Send answer" }));
    await flush();
    expect(f.api.answer).toHaveBeenCalledWith(3, "The pink long-life one.");
    expect(screen.queryByText("Answering Chris P.")).toBeNull();
    expect(toast()).toContain("Answer sent. Chris P. sees it now.");
    await fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    await flush();
    expect(f.api.undo).toHaveBeenCalledWith(501);
  });

  it("signed out, Answer asks who you are first", async () => {
    const theirs = { ...POST, id: 3, author: author(CHRIS) };
    await mount(fakeApi({ posts: [theirs] }));
    await fireEvent.click(tabButton(/Answer/));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Answer" }));
    await flush();
    expect(screen.getByRole("group", { name: "People on the roster" })).toBeTruthy();
    await fireEvent.click(within(screen.getByRole("group", { name: "People on the roster" })).getByRole("button", { name: /Jordan R\./ }));
    await flush();
    expect(screen.getByText("Answering Chris P.")).toBeTruthy();
  });
});

describe("Approve", () => {
  async function approveScreen(posts: Post[]) {
    const f = fakeApi({ posts });
    const s = await mount(f, DANA);
    await fireEvent.click(tabButton(/Approve/));
    await flush();
    return { f, s };
  }
  const press = async (name: string) => {
    await fireEvent.click(screen.getByRole("button", { name }));
    await wait(300); // the card flies off first
    await flush();
  };

  it("a technician never sees Approve", async () => {
    await mount(fakeApi({ posts: [answeredPost()] }), JORDAN);
    expect(tabs()).not.toContain("Approve1");
    expect(tabs().some((t) => t.startsWith("Approve"))).toBe(false);
  });

  it("Approve on a job's question approves and files the note under that job, with Undo", async () => {
    const post = answeredPost();
    const { f } = await approveScreen([post]);
    expect(screen.getByText("58 ft-lb, then stake it.")).toBeTruthy();
    f.setActivity([entry("note_added", { id: 602, answer_id: 31 }), entry("approve", { id: 601, answer_id: 31 })]);
    await press("Approve");
    expect(f.api.approve).toHaveBeenCalledWith(31, undefined);
    expect(f.api.addNote).toHaveBeenCalledWith(31, expect.objectContaining({ target_doc: "front-brake-pads" }));
    expect(toast()).toContain("Approved. It's in Docs under");
    await fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    await flush();
    expect(f.api.undo.mock.calls.map((c) => c[0])).toEqual([602, 601]);
  });

  it("with more than one document that fits, the shop's search suggests one and the lead confirms it", async () => {
    const post = answeredPost({ job: null });
    const { f } = await approveScreen([post]);
    await press("Approve");
    expect(f.api.approve).toHaveBeenCalledWith(31, undefined);
    expect(f.api.addNote).not.toHaveBeenCalled();
    // The question and the approved answer, as content words, scoped to the post's vehicle.
    expect(f.api.search).toHaveBeenCalledWith("rear hub nut torque tarn 58 ft-lb stake", "Tarn sedan");
    const front = DOCS.find((d) => d.doc === "front-brake-pads")!;
    expect(screen.getByText("Best match")).toBeTruthy();
    await fireEvent.click(screen.getByRole("button", { name: `File under ${front.title}` }));
    await flush();
    expect(f.api.addNote).toHaveBeenCalledWith(31, expect.objectContaining({ target_doc: "front-brake-pads" }));
  });

  it("a failed search still lets the lead pick, with no suggestion", async () => {
    const post = answeredPost({ job: null });
    const f = fakeApi({ posts: [post] });
    f.api.search.mockRejectedValueOnce(new Error("down"));
    await mount(f, DANA);
    await fireEvent.click(tabButton(/Approve/));
    await flush();
    await press("Approve");
    expect(screen.queryByText("Best match")).toBeNull();
    await fireEvent.click(screen.getAllByRole("button").find((b) => b.classList.contains("card") && /Rear brake pad/.test(b.textContent ?? ""))!);
    await flush();
    expect(f.api.addNote).toHaveBeenCalledWith(31, expect.objectContaining({ target_doc: "rear-brake-pads" }));
  });

  it("Reject sends the answer back and says the question is open again", async () => {
    const { f } = await approveScreen([answeredPost()]);
    await press("Reject");
    expect(f.api.reject).toHaveBeenCalledWith(31);
    expect(f.api.approve).not.toHaveBeenCalled();
    expect(toast()).toContain("Rejected. It's open for a better answer.");
  });

  it("a refused approval says so and keeps the card", async () => {
    const post = answeredPost();
    const f = fakeApi({ posts: [post] });
    f.api.approve.mockRejectedValueOnce(new ApiError("invalid_input", "x", 409));
    await mount(f, DANA);
    await fireEvent.click(tabButton(/Approve/));
    await flush();
    await press("Approve");
    expect(toast()).toContain("Couldn't approve that. It may have changed.");
    expect(f.api.addNote).not.toHaveBeenCalled();
    expect(screen.getByText("58 ft-lb, then stake it.")).toBeTruthy();
  });

  it("Save for later sets it aside on this device; Undo puts it back", async () => {
    const { s } = await approveScreen([answeredPost()]);
    await press("Save for later");
    expect(toast()).toContain("Saved for later.");
    expect(screen.getByRole("button", { name: "1 for later" })).toBeTruthy();
    expect(JSON.parse(s.storage.getItem(`shoptalk.stash.${DANA.id}`)!)).toEqual([7]);
    await fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    await flush();
    expect(screen.queryByRole("button", { name: "1 for later" })).toBeNull();
  });

  it("the pencil edits the answer, and Approve sends the edit", async () => {
    const { f } = await approveScreen([answeredPost()]);
    await fireEvent.click(screen.getByRole("button", { name: "Edit before approving" }));
    await flush();
    const field = screen.getByRole("textbox", { name: "Answer to save" }) as HTMLTextAreaElement;
    expect(field.value).toBe("58 ft-lb, then stake it.");
    await fireEvent.input(field, { target: { value: "58 ft-lb, then stake the nut." } });
    await fireEvent.click(screen.getByRole("button", { name: "Save to shop notes" }));
    await flush();
    expect(f.api.approve).toHaveBeenCalledWith(31, "58 ft-lb, then stake the nut.");
    expect(toast()).toContain("Approved with your edit");
  });
});

describe("switching person", () => {
  it("Switch person signs out, drops the toast's Undo and asks who is next", async () => {
    const f = fakeApi();
    const s = await mount(f, JORDAN);
    await askMiss(f, "rear wheel bearing nut torque");
    await fireEvent.click(screen.getByRole("button", { name: "Send to the shop" }));
    await flush();
    expect(toast()).toContain("Sent to the shop.");
    await fireEvent.click(screen.getByRole("button", { name: "Jordan R., your activity" }));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Switch person" }));
    await flush();
    expect(f.api.signout).toHaveBeenCalled();
    expect(s.session.get().employee).toBeNull();
    expect(toast()).toBe("");
    expect(screen.getByRole("group", { name: "People on the roster" })).toBeTruthy();
  });
});

describe("Share a tip", () => {
  it("is offered on Answer in team mode; saving it shows Undo, which takes it back", async () => {
    const f = fakeApi();
    f.setActivity([]);
    await mount(f, JORDAN);
    await fireEvent.click(tabButton(/Answer/));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: /Share a tip/ }));
    await flush();
    await fireEvent.input(screen.getByRole("textbox", { name: "Your tip" }), { target: { value: "Back the slide pins out by hand." } });
    // Ask's vehicle is already chosen.
    const tarn = within(screen.getByRole("group", { name: "Which vehicle is it for?" })).getByRole("button", { name: "Tarn sedan" });
    expect(tarn.getAttribute("aria-pressed")).toBe("true");
    await fireEvent.click(screen.getByRole("button", { name: "Save tip" }));
    await flush();
    expect(f.api.createTip.mock.calls[0][0]).toMatchObject({ text: "Back the slide pins out by hand.", vehicle: "Tarn sedan", job: null });
    expect(screen.queryByRole("textbox", { name: "Your tip" })).toBeNull();
    expect(toast()).toContain("Tip saved. A lead checks it before it goes in Docs.");
    await fireEvent.click(screen.getByRole("button", { name: "Undo" }));
    await flush();
    expect(f.api.undo).toHaveBeenCalledWith(950);
  });

  it("signed out, it asks who you are first", async () => {
    await mount(fakeApi());
    await fireEvent.click(tabButton(/Answer/));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: /Share a tip/ }));
    await flush();
    await fireEvent.click(within(screen.getByRole("group", { name: "People on the roster" })).getByRole("button", { name: /Jordan R\./ }));
    await flush();
    expect(screen.getByRole("textbox", { name: "Your tip" })).toBeTruthy();
  });

  it("a scripted session offers no tips", async () => {
    await mount(fakeApi({ mode: "session" }), JORDAN);
    await fireEvent.click(tabButton(/Answer/));
    await flush();
    expect(screen.queryByRole("button", { name: /Share a tip/ })).toBeNull();
  });
});
