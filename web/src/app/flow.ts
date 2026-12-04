// Pure rules behind the Ask / Answer / Approve screens, the activity sheet, the tracker and the
// docs library, kept out of the components so every screen says the same thing.

import type {
  ActivityEntry, Blocked, DocSummary, DocVersion, Note, Post, SearchHit, SearchResponse, Status, Thread,
} from "../lib/types";

// --- who stands behind a note ---------------------------------------------------------------

/** "From Chris P., approved by Dana M.", saying so when a lead changed the text as they approved
 * it. A note saved before the marker existed has no `edited_by` and reads as unedited. */
export function noteByline(n: Note): string {
  const ed = n.edited_by;
  if (!ed) return `From ${n.author.name}, approved by ${n.approver.name}`;
  if (ed.id === n.approver.id) return `From ${n.author.name}, edited and approved by ${n.approver.name}`;
  return `From ${n.author.name}, edited by ${ed.name}, approved by ${n.approver.name}`;
}

// --- question stages ------------------------------------------------------------------------

const STAGE: Record<Status, string> = {
  open: "Waiting for an answer",
  answered: "Waiting for approval",
  approved: "Approved",
};
/** The stage a question is at, in the same words on every screen. */
export const stageName = (s: Status) => STAGE[s];
/** The dot colour for a stage: none while waiting, signal for approval, ok when approved. */
export const stageTone = (s: Status): "" | "sig" | "ok" => (s === "open" ? "" : s === "answered" ? "sig" : "ok");

// --- people and time ------------------------------------------------------------------------

export const initials = (name: string) =>
  name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("");

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const midnight = (t: number) => {
  const d = new Date(t);
  return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
};
export function dayLabel(iso: string, now: number = Date.now()): string {
  const t = new Date(iso).getTime();
  const days = Math.round((midnight(now) - midnight(t)) / 86_400_000);
  if (days <= 0) return "Today";
  if (days === 1) return "Yesterday";
  const d = new Date(t);
  return `${MONTHS[d.getMonth()]} ${d.getDate()}`;
}
export function clock(iso: string): string {
  const d = new Date(iso);
  return `${d.getHours() % 12 || 12}:${String(d.getMinutes()).padStart(2, "0")}`;
}

// --- activity -------------------------------------------------------------------------------

export type Icon = "mic" | "pencil" | "chat" | "check" | "x" | "history" | "undo" | "box";
export interface Line {
  text: string;
  sub: string | null;
  tone: "" | "ok" | "cau" | "sig";
  icon: Icon;
}

/** What a change was, in the person's own words. An undo names the change it undid. */
export function activityLine(e: ActivityEntry, original?: ActivityEntry, titles: Record<string, string> = {}): Line {
  const doc = e.doc ? titles[e.doc] ?? e.doc : null;
  switch (e.kind) {
    case "question":
      return { text: "You asked the shop", sub: e.question, tone: "sig", icon: "mic" };
    case "tip":
      return { text: "You recorded a tip", sub: e.question, tone: "sig", icon: "pencil" };
    case "answer":
      return { text: "You answered a question", sub: e.question, tone: "ok", icon: "chat" };
    case "approve":
      return { text: e.edited ? "You approved an answer, with your edit" : "You approved an answer", sub: e.text ?? e.question, tone: "ok", icon: "check" };
    case "reject":
      return { text: "You rejected an answer", sub: e.question, tone: "cau", icon: "x" };
    case "note_added":
      return { text: doc ? `You added a note to ${doc}` : "You added a note to Docs", sub: e.text, tone: "ok", icon: "check" };
    case "note_removed":
      return { text: doc ? `You removed a note from ${doc}` : "You removed a note from Docs", sub: e.text, tone: "cau", icon: "x" };
    case "restore":
      return { text: "You restored an older version", sub: doc, tone: "", icon: "history" };
    case "undo": {
      const was = original ? activityLine(original, undefined, titles) : null;
      const what = was ? was.text.replace(/^You /, "") : "a change";
      return { text: `You undid: ${what}`, sub: was?.sub ?? null, tone: "", icon: "undo" };
    }
  }
}

const BLOCKED: Record<Blocked, string> = {
  answered: "Already answered",
  approved: "A lead already checked it",
  rejected: "A lead sent it back",
  changed: "Already changed",
  undone: "",
  undo: "",
};
export const blockedText = (b: Blocked) => BLOCKED[b];

// --- approve queue and the stash ---------------------------------------------------------------

/** Answered posts waiting for a lead, oldest first; stashed ones wait in their own pile, and one
 * brought back from the pile goes on top. */
export function approveQueue(posts: Post[], stashed: Set<number>, focus: number | null): Post[] {
  const list = posts
    .filter((p) => p.status === "answered" && !stashed.has(p.id))
    .sort((a, b) => a.created_at.localeCompare(b.created_at) || a.id - b.id);
  const i = list.findIndex((p) => p.id === focus);
  if (i > 0) list.unshift(list.splice(i, 1)[0]);
  return list;
}

const stashKey = (leadId: string) => `shoptalk.stash.${leadId}`;
/** A lead's stash lives on this device only: it is a reminder, not shared state. */
export function readStash(storage: Storage | null, leadId: string): number[] {
  try {
    const raw = storage?.getItem(stashKey(leadId));
    const ids = raw ? JSON.parse(raw) : [];
    return Array.isArray(ids) ? ids.filter((x): x is number => Number.isInteger(x)) : [];
  } catch {
    return [];
  }
}
export function writeStash(storage: Storage | null, leadId: string, ids: number[]) {
  try {
    storage?.setItem(stashKey(leadId), JSON.stringify(ids));
  } catch {
    /* storage blocked: the stash lasts for this page only */
  }
}

// --- docs library -------------------------------------------------------------------------------

/** The shop's name. Invented for the pilot, like every value in the shop's documents. */
export const SHOP_NAME = "Harbor Auto";

export type DocSort = "az" | "recent" | "vehicle";
export interface DocsUi {
  q: string;
  vehicle: string;
  system: string;
  sort: DocSort;
}
export interface DocResult {
  doc: DocSummary;
  /** Where the search matched inside the doc; null when the title or labels matched (or no search). */
  match: { where: string; text: string } | null;
  updated: string | null;
}

/** The library after search, filters and sort. Titles and labels match on the device; passage text
 * matches come from the server's search (`hits`). `updated` is each doc's newest note version. */
export function docResults(docs: DocSummary[], hits: SearchHit[], updated: Record<string, string>, ui: DocsUi): DocResult[] {
  const q = ui.q.trim().toLowerCase();
  let list: DocResult[] = docs.flatMap((doc): DocResult[] => {
    const updatedAt = updated[doc.doc] ?? null;
    if (!q || [doc.title, doc.vehicle, doc.system].some((t) => t.toLowerCase().includes(q))) {
      return [{ doc, match: null, updated: updatedAt }];
    }
    const hit = hits.find((h) => h.doc === doc.doc);
    return hit ? [{ doc, match: { where: hit.section, text: hit.snippet }, updated: updatedAt }] : [];
  });
  if (ui.vehicle !== "All") list = list.filter((r) => r.doc.vehicle === ui.vehicle);
  if (ui.system !== "All") list = list.filter((r) => r.doc.system === ui.system);
  const az = (a: DocResult, b: DocResult) =>
    a.doc.title.localeCompare(b.doc.title) || a.doc.vehicle.localeCompare(b.doc.vehicle);
  const byVehicle = (a: DocResult, b: DocResult) => a.doc.vehicle.localeCompare(b.doc.vehicle) || az(a, b);
  const recent = (a: DocResult, b: DocResult) =>
    (b.updated ?? "").localeCompare(a.updated ?? "") || az(a, b);
  return list.sort(ui.sort === "recent" ? recent : ui.sort === "vehicle" ? byVehicle : az);
}

export function highlight(text: string, q: string): { text: string; mark: boolean }[] {
  const needle = q.trim().toLowerCase();
  const i = needle ? text.toLowerCase().indexOf(needle) : -1;
  if (i < 0) return [{ text, mark: false }];
  return [
    { text: text.slice(0, i), mark: false },
    { text: text.slice(i, i + needle.length), mark: true },
    { text: text.slice(i + needle.length), mark: false },
  ].filter((p) => p.text);
}

// --- version history ----------------------------------------------------------------------------

export type NoteChange = { kind: "same" | "add" | "del"; note: Note };
/** A version's notes against the version before it: kept, added, then removed. */
export function diffNotes(prev: Note[], cur: Note[]): NoteChange[] {
  const before = new Set(prev.map((n) => n.note_id));
  const after = new Set(cur.map((n) => n.note_id));
  return [
    ...cur.map((note) => ({ kind: before.has(note.note_id) ? "same" : "add", note }) as NoteChange),
    ...prev.filter((n) => !after.has(n.note_id)).map((note) => ({ kind: "del", note }) as NoteChange),
  ];
}
const CHANGE: Record<DocVersion["change"], string> = {
  note_added: "added a note",
  note_removed: "removed a note",
  restored: "restored an older version",
};
export const versionLine = (v: Pick<DocVersion, "change">) => CHANGE[v.change];

// --- question tracker ---------------------------------------------------------------------------

export interface TrackerRow {
  title: string;
  detail: string;
  quote: string | null;
  state: "done" | "now" | "";
}
/** The five steps a question goes through, and how far this one has got. */
export function trackerRows(t: Thread, meId: string | null): TrackerRow[] {
  const answer = t.approval ? t.answers.find((a) => a.id === t.approval!.answer_id) ?? t.answers[0] : t.answers[0];
  const rows = [
    { title: t.author.id === meId ? "You asked" : `${t.author.name} asked`, detail: `${clock(t.created_at)}. The manuals didn't say, so ShopTalk didn't guess.`, quote: null },
    { title: "Sent to the shop", detail: "Everyone on shift can see it.", quote: null },
    answer
      ? { title: `${answer.author.id === meId ? "You" : answer.author.name} answered`, detail: clock(answer.created_at), quote: answer.text }
      : { title: "Someone answers", detail: "Waiting.", quote: null },
    {
      title: "Approved by a lead",
      detail: t.approval ? `${t.approval.lead.name} approved it.` : answer ? "Waiting for approval." : "A lead makes sure the answer is right.",
      quote: null,
    },
    {
      title: "Saved for everyone",
      detail: t.status === "approved" ? "It's in Docs, so nobody has to ask again." : "Then it's in Docs, so nobody has to ask again.",
      quote: null,
    },
  ];
  const reached = t.status === "open" ? 2 : t.status === "answered" ? 3 : 5;
  return rows.map((r, i) => ({
    ...r,
    state: i < reached ? (i === reached - 1 && t.status !== "approved" ? "now" : "done") : "",
  }));
}

// --- where an approved answer goes ----------------------------------------------------------------

export interface Ranked {
  /** The documents the note may go to, best match first. */
  targets: DocSummary[];
  /** The clear best match, or null when the search found nothing among the allowed documents. */
  suggested: DocSummary | null;
}
/** Rank the allowed documents by the shop's own document search (local, no model) on the question
 * and its answer: a section matching every word counts most, then the related fallback, higher
 * ranks first. The lead still confirms: a suggestion never files a note by itself. */
export function rankTargets(targets: DocSummary[], res: Pick<SearchResponse, "results" | "related"> | null): Ranked {
  const score = new Map<string, number>();
  const add = (doc: string, n: number) => score.set(doc, (score.get(doc) ?? 0) + n);
  (res?.results ?? []).forEach((h, i) => add(h.doc, 10 + Math.max(0, 5 - i)));
  (res?.related ?? []).forEach((h, i) => add(h.doc, Math.max(1, 5 - i)));
  const order = new Map(targets.map((d, i) => [d.doc, i]));
  const ranked = [...targets].sort(
    (a, b) => (score.get(b.doc) ?? 0) - (score.get(a.doc) ?? 0) || order.get(a.doc)! - order.get(b.doc)!,
  );
  const top = ranked[0];
  return { targets: ranked, suggested: top && (score.get(top.doc) ?? 0) > 0 ? top : null };
}
