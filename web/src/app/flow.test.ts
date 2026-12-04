import { describe, expect, it } from "vitest";
import type { ActivityEntry, DocSummary, DocVersion, Note, Post, SearchHit, Thread } from "../lib/types";
import {
  activityLine, approveQueue, blockedText, clock, dayLabel, diffNotes, docResults, highlight, initials,
  noteByline, rankTargets, readStash, stageName, stageTone, trackerRows, versionLine, writeStash,
} from "./flow";

const person = (id: string, name: string, role: "lead" | "technician" | null = "technician") => ({ id, name, role });
const post = (over: Partial<Post> = {}): Post => ({
  id: 1, kind: "question", author: person("4417", "Jordan R."), question: "Where do used oil filters go?",
  severity: "low", severity_classified: true, vehicle: null, job: null, system: null,
  created_at: "2026-12-01T09:00:00Z", answer_count: 0, latest_answer_at: null, latest_reply_at: null,
  approved: false, status: "open", ...over,
});
const entry = (over: Partial<ActivityEntry> = {}): ActivityEntry => ({
  id: 1, kind: "question", created_at: "2026-12-01T09:00:00Z", post_id: 1, answer_id: null, note_id: null, doc: null,
  question: "Where's the spare jack?", status: "open", text: null, edited: false, undone: false, undo_of: null,
  undoable: true, blocked: null, ...over,
});
const note = (id: number, text: string): Note => ({
  note_id: id, post_id: 1, answer_id: id, target_doc: "oil", text, author: person("3301", "Chris P."),
  approver: person("5120", "Dana M.", "lead"), publisher: person("5120", "Dana M.", "lead"),
  published_at: "2026-12-01T09:00:00Z", simulated: true,
});

describe("stages", () => {
  it("names every stage the same way everywhere", () => {
    expect(stageName("open")).toBe("Waiting for an answer");
    expect(stageName("answered")).toBe("Waiting for approval");
    expect(stageName("approved")).toBe("Approved");
    expect([stageTone("open"), stageTone("answered"), stageTone("approved")]).toEqual(["", "sig", "ok"]);
  });
});

describe("people and time", () => {
  it("initials from a roster name", () => {
    expect(initials("Jordan R.")).toBe("JR");
    expect(initials("Dana")).toBe("D");
  });
  it("day labels and clock", () => {
    const now = new Date(2026, 11, 1, 15, 0).getTime();
    expect(dayLabel(new Date(2026, 11, 1, 9, 5).toISOString(), now)).toBe("Today");
    expect(dayLabel(new Date(2026, 10, 30, 9, 5).toISOString(), now)).toBe("Yesterday");
    expect(dayLabel(new Date(2026, 10, 27, 9, 5).toISOString(), now)).toBe("Nov 27");
    expect(clock(new Date(2026, 11, 1, 9, 5).toISOString())).toBe("9:05");
    expect(clock(new Date(2026, 11, 1, 16, 40).toISOString())).toBe("4:40");
  });
});

describe("activity", () => {
  it("says what each change was", () => {
    expect(activityLine(entry())).toMatchObject({ text: "You asked the shop", sub: "Where's the spare jack?", icon: "mic" });
    expect(activityLine(entry({ kind: "answer", text: "On the back wall." }))).toMatchObject({
      text: "You answered a question", sub: "Where's the spare jack?",
    });
    expect(activityLine(entry({ kind: "approve", text: "On the back wall.", edited: true })).text).toBe("You approved an answer, with your edit");
    expect(activityLine(entry({ kind: "reject" })).text).toBe("You rejected an answer");
    expect(activityLine(entry({ kind: "restore", question: null, doc: "oil" }), undefined, { oil: "Oil change" }).sub).toBe("Oil change");
  });
  it("an undo names what it undid", () => {
    const original = entry({ id: 4, kind: "answer" });
    const line = activityLine(entry({ id: 5, kind: "undo", undo_of: 4 }), original);
    expect(line.text).toBe("You undid: answered a question");
    expect(line.icon).toBe("undo");
  });
  it("says why an entry can't be undone", () => {
    expect(blockedText("answered")).toBe("Already answered");
    expect(blockedText("approved")).toBe("A lead already checked it");
    expect(blockedText("rejected")).toBe("A lead sent it back");
    expect(blockedText("changed")).toBe("Already changed");
    expect(blockedText("undone")).toBe("");
  });
});

describe("approve queue", () => {
  const posts = [
    post({ id: 1, status: "open" }),
    post({ id: 2, status: "answered", created_at: "2026-12-01T09:10:00Z" }),
    post({ id: 3, status: "answered", created_at: "2026-12-01T09:05:00Z", kind: "tip" }),
    post({ id: 4, status: "approved" }),
    post({ id: 5, status: "answered", created_at: "2026-12-01T09:20:00Z" }),
  ];
  it("holds answered posts, oldest first, without the stashed ones", () => {
    expect(approveQueue(posts, new Set(), null).map((p) => p.id)).toEqual([3, 2, 5]);
    expect(approveQueue(posts, new Set([2]), null).map((p) => p.id)).toEqual([3, 5]);
  });
  it("a post brought back from the stash goes on top", () => {
    expect(approveQueue(posts, new Set(), 5).map((p) => p.id)).toEqual([5, 3, 2]);
  });
  it("the stash is kept per lead and survives bad storage", () => {
    const store = new Map<string, string>();
    const storage = {
      getItem: (k: string) => store.get(k) ?? null,
      setItem: (k: string, v: string) => void store.set(k, v),
    } as unknown as Storage;
    writeStash(storage, "5120", [2, 7]);
    expect(readStash(storage, "5120")).toEqual([2, 7]);
    expect(readStash(storage, "6001")).toEqual([]);
    store.set("shoptalk.stash.5120", "not json");
    expect(readStash(storage, "5120")).toEqual([]);
    expect(readStash(null, "5120")).toEqual([]);
    const throwing = { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("blocked"); } } as unknown as Storage;
    expect(readStash(throwing, "5120")).toEqual([]);
    expect(() => writeStash(throwing, "5120", [1])).not.toThrow();
  });
});

describe("docs library", () => {
  const docs: DocSummary[] = [
    { doc: "oil-tarn", title: "Oil change", vehicle: "Tarn sedan", system: "Engine", synthetic: true, steps: 5, hazards: 0 },
    { doc: "oil-larch", title: "Oil change", vehicle: "Larch pickup", system: "Engine", synthetic: true, steps: 5, hazards: 0 },
    { doc: "tires", title: "Tire rotation", vehicle: "Larch pickup", system: "Wheels", synthetic: true, steps: 3, hazards: 0 },
    { doc: "battery", title: "Battery replacement", vehicle: "all vehicles", system: "Electrical", synthetic: true, steps: 4, hazards: 1 },
  ];
  const ui = { q: "", vehicle: "All", system: "All", sort: "az" as const };
  it("sorts A to Z, then by vehicle", () => {
    expect(docResults(docs, [], {}, ui).map((r) => r.doc.doc)).toEqual(["battery", "oil-larch", "oil-tarn", "tires"]);
    expect(docResults(docs, [], {}, { ...ui, sort: "vehicle" }).map((r) => r.doc.doc)).toEqual(["battery", "oil-larch", "tires", "oil-tarn"]);
  });
  it("recently updated puts docs with notes first, newest first", () => {
    const updated = { tires: "2026-11-29T10:00:00Z", "oil-tarn": "2026-11-30T10:00:00Z" };
    expect(docResults(docs, [], updated, { ...ui, sort: "recent" }).map((r) => r.doc.doc)).toEqual(["oil-tarn", "tires", "battery", "oil-larch"]);
  });
  it("filters by vehicle and system", () => {
    expect(docResults(docs, [], {}, { ...ui, vehicle: "Larch pickup" }).map((r) => r.doc.doc)).toEqual(["oil-larch", "tires"]);
    expect(docResults(docs, [], {}, { ...ui, system: "Engine" }).map((r) => r.doc.doc)).toEqual(["oil-larch", "oil-tarn"]);
  });
  it("search matches titles and labels, then the server's passage hits", () => {
    const hits: SearchHit[] = [{ chunk_id: "battery#2", doc: "battery", section: "2. Disconnect", snippet: "Disconnect the black cable first.", synthetic: true }];
    const byTitle = docResults(docs, [], {}, { ...ui, q: "oil" });
    expect(byTitle.map((r) => r.doc.doc)).toEqual(["oil-larch", "oil-tarn"]);
    expect(byTitle[0].match).toBeNull();
    const byText = docResults(docs, hits, {}, { ...ui, q: "cable" });
    expect(byText.map((r) => r.doc.doc)).toEqual(["battery"]);
    expect(byText[0].match).toEqual({ where: "2. Disconnect", text: "Disconnect the black cable first." });
  });
  it("highlight splits text around the query, ignoring case", () => {
    expect(highlight("Oil change", "OIL")).toEqual([{ text: "Oil", mark: true }, { text: " change", mark: false }]);
    expect(highlight("Oil change", "")).toEqual([{ text: "Oil change", mark: false }]);
    expect(highlight("Oil change", "zzz")).toEqual([{ text: "Oil change", mark: false }]);
  });
});

describe("version history", () => {
  it("marks added and removed notes against the version before", () => {
    const a = note(1, "Use a new washer."), b = note(2, "Hand-tighten the filter.");
    expect(diffNotes([a], [a, b])).toEqual([{ kind: "same", note: a }, { kind: "add", note: b }]);
    expect(diffNotes([a, b], [b])).toEqual([{ kind: "same", note: b }, { kind: "del", note: a }]);
  });
  it("says what each version did", () => {
    const v = (change: DocVersion["change"]) => ({ change }) as DocVersion;
    expect(versionLine(v("note_added"))).toBe("added a note");
    expect(versionLine(v("note_removed"))).toBe("removed a note");
    expect(versionLine(v("restored"))).toBe("restored an older version");
  });
});

describe("tracker", () => {
  const thread = (over: Partial<Thread> = {}): Thread => ({
    ...post(), answers: [], approval: null, notes: [], ...over,
  });
  it("a waiting question is at Sent to the shop", () => {
    const rows = trackerRows(thread(), "4417");
    expect(rows.map((r) => r.title)).toEqual(["You asked", "Sent to the shop", "Someone answers", "Approved by a lead", "Saved for everyone"]);
    expect(rows.map((r) => r.state)).toEqual(["done", "now", "", "", ""]);
  });
  it("an answered question names who answered and quotes it", () => {
    const answer = { id: 9, post_id: 1, author: person("6001", "Sam K."), text: "On the back wall.", votes: 0, approved: false, created_at: "2026-12-01T09:31:00Z" };
    const rows = trackerRows(thread({ status: "answered", answer_count: 1, answers: [answer] }), "4417");
    expect(rows[2]).toMatchObject({ title: "Sam K. answered", quote: "On the back wall.", state: "now" });
    expect(rows[3].detail).toBe("Waiting for approval.");
  });
  it("an approved question is done all the way", () => {
    const answer = { id: 9, post_id: 1, author: person("6001", "Sam K."), text: "On the back wall.", votes: 0, approved: true, created_at: "2026-12-01T09:31:00Z" };
    const rows = trackerRows(thread({
      status: "approved", approved: true, answer_count: 1, answers: [answer],
      approval: { answer_id: 9, lead: person("5120", "Dana M.", "lead"), approved_at: "2026-12-01T10:00:00Z" },
    }), "4417");
    expect(rows.map((r) => r.state)).toEqual(["done", "done", "done", "done", "done"]);
    expect(rows[3].detail).toBe("Dana M. approved it.");
  });
  it("someone else's question names who asked", () => {
    expect(trackerRows(thread(), "6001")[0].title).toBe("Jordan R. asked");
  });
});

describe("where an approved answer goes", () => {
  const doc = (id: string): DocSummary => ({ doc: id, title: id, vehicle: "Tarn sedan", system: "Brakes", synthetic: true } as DocSummary);
  const hit = (d: string): SearchHit => ({ chunk_id: `${d}#1`, doc: d, section: "1", snippet: "", synthetic: true });
  const targets = ["brake-fluid-flush", "front-brake-pads", "rear-brake-pads"].map(doc);

  it("an exact match outranks related ones, and a better rank outranks a worse one", () => {
    const r = rankTargets(targets, { results: [hit("rear-brake-pads")], related: [hit("front-brake-pads"), hit("front-brake-pads")] });
    expect(r.targets.map((d) => d.doc)).toEqual(["rear-brake-pads", "front-brake-pads", "brake-fluid-flush"]);
    expect(r.suggested?.doc).toBe("rear-brake-pads");
  });

  it("only related hits still suggest the strongest", () => {
    const r = rankTargets(targets, { results: [], related: [hit("brake-fluid-flush"), hit("front-brake-pads")] });
    expect(r.suggested?.doc).toBe("brake-fluid-flush");
  });

  it("hits outside the allowed documents never become the suggestion", () => {
    const r = rankTargets(targets, { results: [hit("oil-change-larch")], related: [hit("osha-brake-clutch-asbestos")] });
    expect(r.suggested).toBeNull();
    expect(r.targets).toEqual(targets);
  });

  it("no search (failed or skipped) keeps the order and suggests nothing", () => {
    const r = rankTargets(targets, null);
    expect(r).toEqual({ targets, suggested: null });
  });
});

describe("noteByline", () => {
  const note = (over: Partial<Note> = {}): Note => ({
    note_id: 1, post_id: 1, answer_id: 1, target_doc: "oil-change", text: "Red drum.",
    author: person("3301", "Chris P."), approver: person("5120", "Dana M.", "lead"),
    publisher: person("5120", "Dana M.", "lead"), published_at: "2026-12-04T10:00:00+00:00",
    edited_by: null, simulated: true, ...over,
  });
  it("names who wrote it and who approved it", () => {
    expect(noteByline(note())).toBe("From Chris P., approved by Dana M.");
  });
  it("says when the approving lead edited it", () => {
    expect(noteByline(note({ edited_by: person("5120", "Dana M.", "lead") }))).toBe("From Chris P., edited and approved by Dana M.");
  });
  it("names a different editor apart from the approver", () => {
    expect(noteByline(note({ edited_by: person("6001", "Sam K.", "lead") }))).toBe("From Chris P., edited by Sam K., approved by Dana M.");
  });
  it("a note saved before the marker existed reads as unedited", () => {
    const { edited_by: _, ...old } = note();
    expect(noteByline(old as Note)).toBe("From Chris P., approved by Dana M.");
  });
});
