// One question at a time: the voice and typed Ask state machine.
//
//   idle ──press──▶ requesting ──mic open──▶ recording ──release (>300 ms) / next press / 30 s──▶ stopping
//     ▲                 │ hold released, cancel          │ pointercancel, capture loss, cancel        │ WAV
//     │                 ▼                                ▼                                            ▼
//     ├──────────────── idle (discarded) ◀───────────────┘                                      transcribing
//     │                                                                                              │ transcript
//     │   typed send / retry / chooser re-ask ─────────────────────────────────────────────────▶ asking
//     └──────────────────────────────────── answer, failure or cancelled outcome ◀──────────────────┘
//
// Each interaction gets a local generation and an immutable context ({vehicle, job, mode}),
// snapshotted at recording start for voice and at send for typed Ask. A completion acts only while
// its generation is still the active one; anything stale is dropped before it can touch the UI,
// history, or issue an Ask. Cancelling invalidates locally first, then cleans up the recorder and
// sends the server cancel.

import { ApiError } from "./api";
import { AudioError } from "./audio";
import type { AskRequest, AskResponse, CancelResponse, WebTranscriptionResponse } from "./types";

/** A press held longer than this sends on release; a shorter one latches recording on. */
export const HOLD_MS = 300;

export type Phase = "idle" | "requesting" | "recording" | "stopping" | "transcribing" | "asking";
export type InputMode = "voice" | "type";

/** The scope a question was asked in. `mode` is how it was asked. Frozen once captured. */
export interface AskContext {
  readonly vehicle: string | null;
  readonly job: string | null;
  readonly mode: InputMode;
}
export interface SavedQuestion {
  /** What the worker said or typed: the Heard line. */
  readonly text: string;
  readonly context: AskContext;
  /** Session mode: the matched catalog line, sent to /api/ask in place of `text`. */
  readonly sent?: string;
}

export type VoiceProblem = "denied" | "microphone" | "unavailable" | "network" | "busy" | "failed";
export type FailReason = "http" | "network" | "cancelled" | "busy";

export type Outcome =
  | { kind: "answer"; question: SavedQuestion; response: AskResponse }
  | { kind: "failed"; question: SavedQuestion; reason: FailReason }
  | { kind: "too_loud" }
  | { kind: "not_in_script"; via: InputMode }
  | { kind: "voice_problem"; reason: VoiceProblem };

export interface OperationState {
  phase: Phase;
  generation: number;
  /** The question being asked while `phase` is "asking". */
  asking: SavedQuestion | null;
  outcome: Outcome | null;
  /** What "Ask again" re-sends; kept until an answer replaces it. */
  retry: SavedQuestion | null;
  /** The service refused with 409 and no later operation has been accepted yet. */
  busy: boolean;
  /** Recording started by a short press: the next press stops it. */
  latched: boolean;
  /** Input level (RMS, 0..1) while recording. */
  level: number;
}

export interface OperationApi {
  ask(req: AskRequest): Promise<AskResponse>;
  transcribe(requestId: string, wav: Blob): Promise<WebTranscriptionResponse>;
  cancel(requestId: string): Promise<CancelResponse>;
}
export interface OperationRecorder {
  start(onLimit: () => void, onLevel?: (rms: number) => void): Promise<void>;
  stop(): Promise<Blob>;
  discard(): void;
}

export interface OperationDeps {
  api: OperationApi;
  recorder: OperationRecorder;
  /** The live job context, read once per interaction (recording start or send). */
  context: () => { vehicle: string | null; job: string | null };
  /** Session mode: the catalog lines this destination accepts. Null (team mode) accepts free text. */
  script?: () => readonly string[] | null;
  /** Ask (the default) or another destination for a transcript, such as the board composer. */
  deliver?: (text: string, context: AskContext) => void;
  /** Called once per answer of the active generation, before any later operation can start. */
  onAnswer?: (question: SavedQuestion, response: AskResponse) => void;
  uuid?: () => string;
  now?: () => number;
}

/** What a transcriber or typist varies in a scripted line (app/catalog.py `_ADMISSIBLE`). Text with
 * any other character has the empty key, which no line has. */
const ADMISSIBLE = /^[A-Za-z0-9 \t\n\r.,?!;:'"\u2018\u2019\u201c\u201d-]*$/;
/** The on-device script rule. Lower-case; curly apostrophes become straight; the word what's
 * becomes what is; apostrophes are dropped; every other character outside a-z, 0-9 and space becomes
 * a space; spaces collapse. Must stay identical to `normalise` in app/catalog.py: both are tested
 * against tests/fixtures/script-key-cases.json. */
export function scriptKey(text: string): string {
  if (!ADMISSIBLE.test(text)) return "";
  return text
    .toLowerCase()
    .replace(/[‘’]/g, "'")
    .replace(/\bwhat's\b/g, "what is")
    .replace(/[^a-z0-9' ]+/g, " ")
    .replace(/'/g, "")
    .split(/\s+/)
    .filter(Boolean)
    .join(" ");
}
/** The catalog line `text` says, or null. */
export function scriptLine(text: string, lines: readonly string[]): string | null {
  const key = scriptKey(text);
  return key === "" ? null : (lines.find((l) => scriptKey(l) === key) ?? null);
}

const IDLE: OperationState = {
  phase: "idle", generation: 0, asking: null, outcome: null, retry: null, busy: false, latched: false, level: 0,
};

export class Operation {
  private deps: OperationDeps;
  private state: OperationState = { ...IDLE };
  private listeners = new Set<(s: OperationState) => void>();
  private gen = 0;
  private voiceContext: AskContext | null = null;
  private serverId: string | null = null; // the in-flight transcription or Ask, for the server cancel
  private holding = false;
  private downAt = 0;
  private disposed = false;

  constructor(deps: OperationDeps) {
    this.deps = deps;
  }

  get(): OperationState {
    return this.state;
  }
  subscribe(run: (s: OperationState) => void): () => void {
    this.listeners.add(run);
    run(this.state);
    return () => this.listeners.delete(run);
  }
  private set(patch: Partial<OperationState>) {
    this.state = { ...this.state, ...patch, generation: this.gen };
    for (const l of this.listeners) l(this.state);
  }
  private live(gen: number) {
    return !this.disposed && gen === this.gen;
  }
  private uuid() {
    return this.deps.uuid ? this.deps.uuid() : crypto.randomUUID();
  }
  private now() {
    return this.deps.now ? this.deps.now() : performance.now();
  }
  private snapshot(mode: InputMode): AskContext {
    const c = this.deps.context();
    return Object.freeze({ vehicle: c.vehicle ?? null, job: c.job ?? null, mode });
  }
  /** Team mode: the text itself. Session mode: the catalog line it says, or null (off-script). */
  private scripted(text: string): { sent?: string } | null {
    const lines = this.deps.script?.() ?? null;
    if (lines === null) return {};
    const line = scriptLine(text, lines);
    return line === null ? null : { sent: line };
  }

  // --- the press gesture -------------------------------------------------------------------

  /** Pointer or key down on the hold-to-ask button. */
  press() {
    if (this.disposed) return;
    const { phase, latched } = this.state;
    if (phase === "idle") {
      this.holding = true;
      this.downAt = this.now();
      void this.startVoice();
    } else if (latched && (phase === "requesting" || phase === "recording")) {
      this.set({ latched: false }); // the next press stops; its release is not a gesture
      void this.finish(this.gen);
    }
  }

  /** Pointer or key up. */
  release() {
    if (!this.holding) return; // already consumed (latched stop, cancel, capture loss)
    this.holding = false;
    const { phase } = this.state;
    if (phase !== "requesting" && phase !== "recording") return;
    if (this.now() - this.downAt > HOLD_MS) {
      if (phase === "requesting") this.cancel(false); // released before permission settled
      else void this.finish(this.gen);
    } else {
      this.set({ latched: true });
    }
  }

  /** Pointercancel while the button is held. */
  pointerCancel() {
    if (!this.holding) return;
    this.holding = false;
    this.cancel(false);
  }

  /** Lost pointer capture. Expected right after pointerup (ignored then); otherwise a cancel. */
  captureLost() {
    this.pointerCancel();
  }

  private async startVoice() {
    const gen = ++this.gen;
    const context = this.snapshot("voice");
    this.voiceContext = context;
    this.set({ phase: "requesting", outcome: null, latched: false, level: 0, asking: null });
    try {
      await this.deps.recorder.start(
        () => void this.finish(gen),
        (rms) => {
          if (this.live(gen) && this.state.phase === "recording") this.set({ level: rms });
        },
      );
    } catch (e) {
      if (!this.live(gen)) return;
      this.holding = false;
      const reason: VoiceProblem = e instanceof AudioError && e.reason === "denied" ? "denied" : "microphone";
      this.set({ phase: "idle", latched: false, outcome: { kind: "voice_problem", reason } });
      return;
    }
    if (!this.live(gen)) return;
    this.set({ phase: "recording" });
  }

  /** Ends a recording and sends it. Runs at most once per generation (release, next press, 30 s). */
  private async finish(gen: number) {
    if (!this.live(gen)) return;
    if (this.state.phase === "requesting") {
      this.cancel(false); // stopped before the mic opened: nothing was recorded
      return;
    }
    if (this.state.phase !== "recording") return;
    const context = this.voiceContext!;
    this.holding = false;
    this.set({ phase: "stopping", latched: false, level: 0 });
    let wav: Blob;
    try {
      wav = await this.deps.recorder.stop();
    } catch (e) {
      if (!this.live(gen)) return;
      const empty = e instanceof AudioError && e.reason === "empty";
      this.set({ phase: "idle", outcome: empty ? { kind: "too_loud" } : { kind: "voice_problem", reason: "microphone" } });
      return;
    }
    if (!this.live(gen)) return;
    const id = this.uuid();
    this.serverId = id;
    this.set({ phase: "transcribing" });
    let result: WebTranscriptionResponse;
    try {
      result = await this.deps.api.transcribe(id, wav);
    } catch (e) {
      if (!this.live(gen)) return;
      this.serverId = null;
      this.set({ phase: "idle", ...transcribeFailure(e) });
      return;
    }
    if (!this.live(gen)) return;
    this.serverId = null;
    this.set({ busy: false }); // the service accepted a new operation
    const text = result.heard.trim();
    if (result.no_speech || !text) {
      this.set({ phase: "idle", outcome: { kind: "too_loud" } });
      return;
    }
    const line = this.scripted(text);
    if (!line) {
      this.set({ phase: "idle", outcome: { kind: "not_in_script", via: "voice" } });
      return;
    }
    if (this.deps.deliver) {
      this.set({ phase: "idle" });
      this.deps.deliver(text, context);
      return;
    }
    await this.run(gen, { text, context, ...line });
  }

  // --- Ask -------------------------------------------------------------------------------

  /** A typed question, with the context snapshotted now. */
  ask(text: string) {
    const trimmed = text.trim();
    if (this.disposed || this.state.phase !== "idle" || !trimmed) return;
    const context = this.snapshot("type");
    const line = this.scripted(trimmed);
    if (!line) {
      this.set({ outcome: { kind: "not_in_script", via: "type" } });
      return;
    }
    void this.run(++this.gen, { text: trimmed, context, ...line });
  }

  /** Ask a saved question in an explicit context (the chooser's re-ask with a chosen vehicle). */
  askWith(question: SavedQuestion) {
    if (this.disposed || this.state.phase !== "idle") return;
    void this.run(++this.gen, { ...question, context: Object.freeze({ ...question.context }) });
  }

  /** "Ask again": the saved text and context, with a fresh UUID. */
  retry() {
    const q = this.state.retry;
    if (this.disposed || this.state.phase !== "idle" || !q) return;
    void this.run(++this.gen, q);
  }

  private async run(gen: number, question: SavedQuestion) {
    const id = this.uuid();
    this.serverId = id;
    this.set({ phase: "asking", asking: question, outcome: null });
    let response: AskResponse;
    try {
      response = await this.deps.api.ask({
        request_id: id,
        text: question.sent ?? question.text,
        vehicle: question.context.vehicle,
        job: question.context.job,
      });
    } catch (e) {
      if (!this.live(gen)) return;
      this.serverId = null;
      if (e instanceof ApiError && e.detail === "not_in_script") {
        this.set({ phase: "idle", asking: null, outcome: { kind: "not_in_script", via: question.context.mode } });
        return;
      }
      const busy = e instanceof ApiError && e.code === "busy";
      const reason: FailReason = busy ? "busy" : e instanceof ApiError && e.status === 0 ? "network" : "http";
      this.set({ phase: "idle", asking: null, retry: question, outcome: { kind: "failed", question, reason }, ...(busy ? { busy: true } : {}) });
      return;
    }
    if (!this.live(gen)) return;
    this.serverId = null;
    const failed = response.verdict === "ERROR" || response.cancelled;
    this.set({
      phase: "idle",
      asking: null,
      busy: false,
      retry: failed ? question : null,
      outcome: { kind: "answer", question, response },
    });
    this.deps.onAnswer?.(question, response);
  }

  /** Reopen a stored answer (from History): shown as it was, with no request and no onAnswer.
   * Only while idle, so it never hides or races a question in flight. "Ask again" re-sends the
   * question when the stored answer did not finish, as after a live one. */
  show(question: SavedQuestion, response: AskResponse): boolean {
    if (this.disposed || this.state.phase !== "idle") return false;
    const failed = response.verdict === "ERROR" || response.cancelled;
    this.set({ asking: null, retry: failed ? question : null, outcome: { kind: "answer", question, response } });
    return true;
  }

  // --- cancel ----------------------------------------------------------------------------

  /** Abandon the current operation: invalidate locally, then discard and send the server cancel.
   * `show` keeps a cancelled-state outcome (with the question kept) when a question was in flight. */
  cancel(show = true) {
    const { phase, asking } = this.state;
    if (phase === "idle") return;
    const serverId = this.serverId;
    this.gen++; // every pending completion of the old generation is now stale
    this.serverId = null;
    this.holding = false;
    const outcome: Outcome | null = show && asking ? { kind: "failed", question: asking, reason: "cancelled" } : null;
    this.set({ phase: "idle", asking: null, latched: false, level: 0, outcome, ...(asking ? { retry: asking } : {}) });
    this.deps.recorder.discard();
    if (serverId) void this.deps.api.cancel(serverId).catch(() => {});
  }

  /** Clear the shown outcome (Try again: the worker records afresh). */
  dismiss() {
    if (this.state.phase === "idle") this.set({ outcome: null });
  }

  /** Unmount: cancel whatever is running; nothing of it reaches the UI afterwards. */
  dispose() {
    this.cancel(false);
    this.disposed = true;
    this.listeners.clear();
  }
}

function transcribeFailure(e: unknown): Partial<OperationState> {
  if (e instanceof ApiError) {
    if (e.detail === "not_in_script") return { outcome: { kind: "not_in_script", via: "voice" } };
    if (e.code === "busy") return { busy: true, outcome: { kind: "voice_problem", reason: "busy" } };
    if (e.code === "configuration_required" || e.code === "not_available") {
      return { outcome: { kind: "voice_problem", reason: "unavailable" } };
    }
    if (e.status === 0) return { outcome: { kind: "voice_problem", reason: "network" } };
  }
  return { outcome: { kind: "voice_problem", reason: "failed" } };
}
