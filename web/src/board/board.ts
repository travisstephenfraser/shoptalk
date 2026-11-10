// Pure rules behind the board screens: the badge's last-view record, answer order, note targets,
// relative times, and the board's transcribe-only voice operation.

import { Operation, scriptKey, type AskContext, type Outcome, type OperationRecorder } from "../lib/operation";
import type { Answer, CancelResponse, DocSummary, Employee, Post, ScriptLine, Severity, WebTranscriptionResponse } from "../lib/types";

/** The real OSHA bulletin: never a note target. */
export const OSHA_DOC = "osha-brake-clutch-asbestos";
/** Per post: the latest answer time the post's author has seen. */
export const SEEN_KEY = "shoptalk.board.seen";

export const BUSY = "Busy, try again in a moment.";
export const OFF_SCRIPT = "That wasn't one of the scripted lines.";

export interface Draft {
  /** A tip (the worker's own knowledge) instead of a question. A tip carries no Ask origin. */
  kind?: "tip";
  /** The question, or a tip's text. */
  question: string;
  vehicle: string | null;
  job: string | null;
  /** The Ask request whose answer this draft came from, so that answer can point at the post. */
  from?: string | null;
  /** The text that Ask request sent (the catalog line in session mode), to tell whether the post
   * is the same question. */
  asked?: string | null;
  /** A tip started from this document's outline in Docs: Back to job returns there. */
  outline?: string;
}

export type BoardView =
  | { kind: "feed" }
  | { kind: "thread"; id: number; tip?: boolean }
  | { kind: "confirm"; draft: Draft }
  | { kind: "posted"; post: Post; outline?: string };

// --- last view (localStorage, every access guarded) ---------------------------------------

export function readSeen(storage: Storage | null): Record<string, string> {
  try {
    const raw = storage?.getItem(SEEN_KEY);
    if (!raw) return {};
    const v = JSON.parse(raw);
    if (!v || typeof v !== "object" || Array.isArray(v)) return {};
    const out: Record<string, string> = {};
    for (const [k, at] of Object.entries(v)) if (typeof at === "string") out[k] = at;
    return out;
  } catch {
    return {};
  }
}

/** Records that the author has seen the post's replies up to `latestReplyAt`. */
export function markSeen(storage: Storage | null, postId: number, latestReplyAt: string | null) {
  if (!latestReplyAt) return;
  try {
    const seen = readSeen(storage);
    seen[String(postId)] = latestReplyAt;
    storage?.setItem(SEEN_KEY, JSON.stringify(seen));
  } catch {
    /* storage blocked: the badge just stays until the next view */
  }
}

/** My posts with a reply (an answer by someone else) newer than my last view of that post. A tip's
 * own answer, or any answer I wrote myself, is not a reply. */
export function unseenCount(posts: Post[], seen: Record<string, string>): number {
  return posts.filter((p) => {
    if (!p.latest_reply_at) return false;
    const last = seen[String(p.id)];
    return !last || Date.parse(p.latest_reply_at) > Date.parse(last);
  }).length;
}

// --- tips ---------------------------------------------------------------------------------

/** A tip's vehicle: none for a job whose document is for every vehicle (a note on that document
 * needs no vehicle), the job document's own vehicle for any other job, and the current vehicle when
 * there is no job. */
export function tipVehicle(jobVehicle: string | null, current: string | null): string | null {
  if (jobVehicle === null) return current;
  return jobVehicle.toLowerCase() === "all vehicles" ? null : jobVehicle;
}

/** An unsent tip, kept while its composer is off screen (another tab). In memory only; the shell
 * clears it on Cancel, Save and Switch person. */
export interface KeptTip {
  /** The draft this text belongs to (the composer's own draft object). */
  draft: Draft;
  text: string;
  vehicle: string | null;
  job: string | null;
  key: string | null;
  keyFor: string;
}
export interface TipKeeper {
  get(): KeptTip | null;
  set(kept: KeptTip | null): void;
}
/** A keeper in this tab's memory: never localStorage. */
export function memoryKeeper(): TipKeeper {
  let kept: KeptTip | null = null;
  return { get: () => kept, set: (k) => void (kept = k) };
}

// --- thread -------------------------------------------------------------------------------

/** The approved answer first, then by Helpful votes, then oldest first. */
export function sortAnswers(answers: Answer[]): Answer[] {
  return [...answers].sort(
    (a, b) => Number(b.approved) - Number(a.approved) || b.votes - a.votes || Date.parse(a.created_at) - Date.parse(b.created_at),
  );
}

const same = (a: string | null | undefined, b: string | null | undefined) => (a ?? "").toLowerCase() === (b ?? "").toLowerCase();

/** The documents a note on this post may go to: the shop's own synthetic documents (never the OSHA
 * bulletin) that fit the post's vehicle and system, and only the post's job when it has one. The
 * server checks the same rule. */
export function noteTargets(post: Pick<Post, "vehicle" | "system" | "job">, docs: DocSummary[]): DocSummary[] {
  return docs.filter(
    (d) =>
      d.synthetic &&
      d.doc !== OSHA_DOC &&
      (post.vehicle === null || same(d.vehicle, post.vehicle)) &&
      (post.system === null || same(d.system, post.system)) &&
      (post.job === null || d.doc === post.job),
  );
}


/** The board's question match key (app/board.py `normalise`): lower-case, whitespace collapsed;
 * punctuation, numbers, units, negation and sides stay. */
export const boardKey = (question: string) => question.toLowerCase().split(/\s+/).filter(Boolean).join(" ");

/** Whether `post`, made from `draft`, is the very question its Ask request asked, by the board's
 * own match: the same normalised question with the same vehicle and job (the system follows the
 * job on both sides). An edited question or a removed tag is a different question. */
export function sameAsAsked(draft: Draft, post: Pick<Post, "question" | "vehicle" | "job">): boolean {
  const asked = draft.asked ?? draft.question;
  return boardKey(post.question) === boardKey(asked) && post.vehicle === draft.vehicle && post.job === draft.job;
}

// --- labels -------------------------------------------------------------------------------

export const SEVERITY: Record<Severity, string> = { high: "High", medium: "Medium", low: "Low" };
export const severityClass = (s: Severity) => (s === "high" ? "is-high" : "is-level");
export const answersLine = (n: number) => `*${n} ${n === 1 ? "answer" : "answers"}`;
export const roleName = (role: Employee["role"] | null) => (role === "lead" ? "Lead" : role === "technician" ? "Technician" : "Not on the roster");

/** "just now", "4 min", "3 h", "yesterday", then the date. */
export function ago(iso: string, now: number): string {
  const mins = Math.floor((now - Date.parse(iso)) / 60_000);
  if (!Number.isFinite(mins)) return "";
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min`;
  if (mins < 24 * 60) return `${Math.floor(mins / 60)} h`;
  if (mins < 48 * 60) return "yesterday";
  return iso.slice(0, 10);
}

/** The document title for a job id, or the id itself. */
export const docTitle = (docs: DocSummary[], doc: string) => docs.find((d) => d.doc === doc)?.title ?? doc;

// --- session script -----------------------------------------------------------------------

/** Every approved way to say these lines: each canonical text and its variants. */
export const sayable = (lines: readonly ScriptLine[]): string[] => lines.flatMap((l) => [l.text, ...l.variants]);

/** The canonical text of the line `text` says, matched against the line or any approved variant
 * by the device's script rule (`scriptKey`), or null. A variant's key can differ from its line's
 * ("It's not" for "It isn't"), so matching the canonical text alone would refuse it. */
export function scriptedLine(text: string, lines: readonly ScriptLine[]): string | null {
  const key = scriptKey(text);
  if (key === "") return null;
  return lines.find((l) => [l.text, ...l.variants].some((said) => scriptKey(said) === key))?.text ?? null;
}

// --- voice --------------------------------------------------------------------------------

export interface BoardVoiceDeps {
  api: { transcribe(id: string, wav: Blob): Promise<WebTranscriptionResponse>; cancel(id: string): Promise<CancelResponse> };
  recorder: OperationRecorder;
  /** Session mode: the catalog lines this field accepts. Null (team mode) accepts free text. */
  script: () => readonly ScriptLine[] | null;
  /** The text to put in the field: the catalog line in session mode, else what was heard. */
  deliver: (text: string) => void;
  uuid?: () => string;
  now?: () => number;
}

/** The Task 11 operation with destination = board: it transcribes and hands the text back; it never
 * calls /api/ask. */
export function boardVoice(d: BoardVoiceDeps): Operation {
  return new Operation({
    api: {
      ask: () => Promise.reject(new Error("The board never asks.")),
      transcribe: (id, wav) => d.api.transcribe(id, wav),
      cancel: (id) => d.api.cancel(id),
    },
    recorder: d.recorder,
    context: () => ({ vehicle: null, job: null }),
    // The operation accepts any approved form; the field gets that form's canonical line.
    script: () => {
      const lines = d.script();
      return lines === null ? null : sayable(lines);
    },
    deliver: (text: string, _c: AskContext) => {
      const lines = d.script();
      d.deliver(lines === null ? text : (scriptedLine(text, lines) ?? text));
    },
    uuid: d.uuid,
    now: d.now,
  });
}

/** The page went hidden (another browser tab, a locked screen): abandon a recording in progress, as
 * Ask does. A clip already being transcribed keeps going. */
export function hiddenStopsRecording(op: Operation, doc: Document = document) {
  if (doc.visibilityState !== "hidden") return;
  const p = op.get().phase;
  if (p === "requesting" || p === "recording") op.cancel(false);
}

/** What a voice outcome on the board says, or null when there is nothing to say. */
export function voiceNotice(o: Outcome | null): { tone: "loud" | "outage" | "plain"; title: string; body: string } | null {
  if (!o) return null;
  if (o.kind === "too_loud") return { tone: "loud", title: "It's loud in here.", body: "The mic picked up more noise than speech." };
  if (o.kind === "not_in_script") return { tone: "plain", title: "Say the scripted line again", body: OFF_SCRIPT };
  if (o.kind !== "voice_problem") return null;
  switch (o.reason) {
    case "denied":
      return { tone: "plain", title: "The microphone is blocked.", body: "Allow it for this page in the browser, or type instead." };
    case "microphone":
      return { tone: "plain", title: "Couldn't open the microphone.", body: "Check that one is connected, or type instead." };
    case "unavailable":
      return { tone: "outage", title: "Voice isn't set up on this computer yet.", body: "Type instead." };
    case "network":
      return { tone: "outage", title: "Couldn't reach ShopTalk on this computer.", body: "Check that it's running, then try again." };
    case "busy":
      return { tone: "plain", title: BUSY, body: "" };
    default:
      return { tone: "outage", title: "Voice didn't work that time.", body: "Try again, or type instead." };
  }
}
