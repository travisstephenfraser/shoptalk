import { describe, expect, it, vi } from "vitest";
import { ApiError } from "./api";
import { AudioError, AudioRecorder, type RecorderDeps } from "./audio";
import { HOLD_MS, Operation, scriptKey, scriptLine, type OperationDeps, type OperationState } from "./operation";

const KEY_CASES = import.meta.glob("../../../tests/fixtures/script-key-cases.json", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
import type { AskRequest, AskResponse, CancelResponse, WebTranscriptionResponse } from "./types";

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
const flush = async () => {
  for (let i = 0; i < 10; i++) await Promise.resolve();
};

function reply(over: Partial<AskResponse> = {}): AskResponse {
  return {
    request_id: "x", heard: "q", type: "step", verdict: "PASS", answer: "79 ft-lb.", warnings: [], sources: [],
    citations: [], timings_ms: {}, usage: [], cancelled: false, error: null, severity: "medium",
    vehicle: "Tarn sedan", job: null, candidates: [], board: null, debug: null, ...over,
  };
}
const heard = (text: string, noSpeech = false): WebTranscriptionResponse => ({
  request_id: "t", heard: text, no_speech: noSpeech, timings_ms: {},
});

/** Fake api whose every call waits until the test settles it. */
function fakeApi() {
  const asks: { req: AskRequest; d: Deferred<AskResponse> }[] = [];
  const transcribes: { id: string; d: Deferred<WebTranscriptionResponse> }[] = [];
  const api = {
    ask: vi.fn((req: AskRequest) => {
      const d = deferred<AskResponse>();
      asks.push({ req, d });
      return d.promise;
    }),
    transcribe: vi.fn((id: string, _wav: Blob) => {
      const d = deferred<WebTranscriptionResponse>();
      transcribes.push({ id, d });
      return d.promise;
    }),
    cancel: vi.fn(async (id: string): Promise<CancelResponse> => ({ request_id: id, cancelled: false })),
  };
  return { api, asks, transcribes };
}

/** Fake recorder: permission resolves at once unless `late`. */
function fakeRecorder(late = false) {
  let onLimit: () => void = () => {};
  let permission = deferred<void>();
  const rec = {
    start: vi.fn((lim: () => void) => {
      onLimit = lim;
      permission = deferred<void>();
      if (!late) permission.resolve();
      return permission.promise;
    }),
    stop: vi.fn(async () => new Blob([new Uint8Array(44)], { type: "audio/wav" })),
    discard: vi.fn(),
  };
  return { rec, limit: () => onLimit(), grant: () => permission.resolve(), deny: (e: unknown) => permission.reject(e) };
}

function setup(o: { late?: boolean; script?: string[] | null } = {}) {
  const { api, asks, transcribes } = fakeApi();
  const r = fakeRecorder(o.late);
  let t = 0;
  let n = 0;
  const ctx = { vehicle: "Tarn sedan" as string | null, job: "front-brake-pads" as string | null };
  const onAnswer = vi.fn();
  const deps: OperationDeps = {
    api,
    recorder: r.rec,
    context: () => ({ ...ctx }),
    script: () => o.script ?? null,
    uuid: () => `uuid-${++n}`,
    now: () => t,
    onAnswer,
  };
  const op = new Operation(deps);
  const states: OperationState[] = [];
  op.subscribe((s) => states.push(s));
  const tick = (ms: number) => (t += ms);
  return { op, api, asks, transcribes, r, ctx, onAnswer, tick, states, state: () => op.get() };
}

/** Hold the button past the threshold and let go. */
async function hold(s: ReturnType<typeof setup>, ms = 600) {
  s.op.press();
  await flush();
  s.tick(ms);
  s.op.release();
  await flush();
}

describe("typed Ask", () => {
  it("snapshots {vehicle, job, mode} at send and uses a fresh UUID", async () => {
    const s = setup();
    s.op.ask("bracket bolt torque");
    s.ctx.vehicle = "Larch pickup"; // the chip moves after send
    expect(s.state().phase).toBe("asking");
    expect(s.asks[0].req).toEqual({ request_id: "uuid-1", text: "bracket bolt torque", vehicle: "Tarn sedan", job: "front-brake-pads" });
    s.asks[0].d.resolve(reply());
    await flush();
    const out = s.state().outcome;
    expect(out?.kind).toBe("answer");
    if (out?.kind !== "answer") throw new Error();
    expect(out.question).toEqual({ text: "bracket bolt torque", context: { vehicle: "Tarn sedan", job: "front-brake-pads", mode: "type" } });
    expect(Object.isFrozen(out.question.context)).toBe(true);
    expect(s.onAnswer).toHaveBeenCalledTimes(1);
    expect(s.state().phase).toBe("idle");
  });

  it("ignores blank text and a second send while one is in flight", async () => {
    const s = setup();
    s.op.ask("   ");
    expect(s.api.ask).not.toHaveBeenCalled();
    s.op.ask("one");
    s.op.ask("two");
    expect(s.api.ask).toHaveBeenCalledTimes(1);
  });
});

describe("voice", () => {
  it("a hold longer than 300 ms sends once on release; transcription and Ask use distinct UUIDs", async () => {
    const s = setup();
    s.op.press();
    await flush();
    expect(s.state().phase).toBe("recording");
    s.tick(HOLD_MS + 1);
    s.op.release();
    await flush();
    expect(s.r.rec.stop).toHaveBeenCalledTimes(1);
    expect(s.transcribes.map((x) => x.id)).toEqual(["uuid-1"]);
    s.transcribes[0].d.resolve(heard("bracket bolt torque"));
    await flush();
    expect(s.asks.map((x) => x.req.request_id)).toEqual(["uuid-2"]);
  });

  it("a short press latches; the next press stops and sends once", async () => {
    const s = setup();
    s.op.press();
    await flush();
    s.tick(120);
    s.op.release();
    await flush();
    expect(s.state()).toMatchObject({ phase: "recording", latched: true });
    expect(s.r.rec.stop).not.toHaveBeenCalled();
    s.tick(2000);
    s.op.press();
    await flush();
    s.op.release(); // the stopping press's own release is not a second gesture
    await flush();
    expect(s.r.rec.stop).toHaveBeenCalledTimes(1);
    expect(s.api.transcribe).toHaveBeenCalledTimes(1);
  });

  it("a chip change during transcription still asks with the context captured at recording start", async () => {
    const s = setup();
    await hold(s);
    s.ctx.vehicle = "Larch pickup";
    s.ctx.job = null;
    s.transcribes[0].d.resolve(heard("bracket bolt torque"));
    await flush();
    expect(s.asks[0].req).toMatchObject({ vehicle: "Tarn sedan", job: "front-brake-pads", text: "bracket bolt torque" });
  });

  it("the context is captured at recording start, not at release", async () => {
    const s = setup();
    s.op.press();
    await flush();
    s.ctx.vehicle = null;
    s.tick(500);
    s.op.release();
    await flush();
    s.transcribes[0].d.resolve(heard("q"));
    await flush();
    expect(s.asks[0].req.vehicle).toBe("Tarn sedan");
  });

  it("no_speech and an empty successful transcript show too loud with zero ask calls", async () => {
    for (const r of [heard("", true), heard("   ")]) {
      const s = setup();
      await hold(s);
      s.transcribes[0].d.resolve(r);
      await flush();
      expect(s.state().outcome).toEqual({ kind: "too_loud" });
      expect(s.api.ask).not.toHaveBeenCalled();
    }
  });

  it("a recording with no audio at all is too loud, not an error", async () => {
    const s = setup();
    s.r.rec.stop.mockRejectedValueOnce(new AudioError("No audio was captured.", "empty"));
    await hold(s);
    expect(s.state().outcome).toEqual({ kind: "too_loud" });
    expect(s.api.transcribe).not.toHaveBeenCalled();
  });

  it("denied permission, unavailable model and transport failure are distinct outcomes", async () => {
    const denied = setup({ late: true });
    denied.op.press();
    denied.r.deny(new AudioError("Microphone permission was denied.", "denied"));
    await flush();
    expect(denied.state().outcome).toEqual({ kind: "voice_problem", reason: "denied" });

    const model = setup();
    await hold(model);
    model.transcribes[0].d.reject(new ApiError("configuration_required", "Provision the model.", 503));
    await flush();
    expect(model.state().outcome).toEqual({ kind: "voice_problem", reason: "unavailable" });

    const net = setup();
    await hold(net);
    net.transcribes[0].d.reject(new ApiError("internal_error", "Could not reach the ShopTalk backend.", 0));
    await flush();
    expect(net.state().outcome).toEqual({ kind: "voice_problem", reason: "network" });
    for (const x of [denied, model, net]) expect(x.api.ask).not.toHaveBeenCalled();
  });

  it("limit and release racing send once", async () => {
    const s = setup();
    s.op.press();
    await flush();
    s.tick(30_000);
    s.r.limit();
    s.op.release();
    s.r.limit();
    await flush();
    expect(s.r.rec.stop).toHaveBeenCalledTimes(1);
    expect(s.api.transcribe).toHaveBeenCalledTimes(1);
  });

  it("the normal capture loss after pointerup does not cancel", async () => {
    const s = setup();
    s.op.press();
    await flush();
    s.tick(800);
    s.op.release();
    s.op.captureLost();
    await flush();
    expect(s.r.rec.discard).not.toHaveBeenCalled();
    expect(s.api.transcribe).toHaveBeenCalledTimes(1);
  });

  it("capture loss or pointercancel while holding discards once and sends nothing", async () => {
    for (const how of ["captureLost", "pointerCancel"] as const) {
      const s = setup();
      s.op.press();
      await flush();
      s.op[how]();
      s.op[how]();
      s.op.release();
      await flush();
      expect(s.r.rec.discard).toHaveBeenCalledTimes(1);
      expect(s.r.rec.stop).not.toHaveBeenCalled();
      expect(s.api.transcribe).not.toHaveBeenCalled();
      expect(s.state().phase).toBe("idle");
    }
  });

  it("a hold released before permission settles discards", async () => {
    const s = setup({ late: true });
    s.op.press();
    await flush();
    expect(s.state().phase).toBe("requesting");
    s.tick(900);
    s.op.release();
    expect(s.r.rec.discard).toHaveBeenCalledTimes(1);
    expect(s.state().phase).toBe("idle");
    s.r.grant();
    await flush();
    expect(s.state().phase).toBe("idle");
    expect(s.r.rec.stop).not.toHaveBeenCalled();
  });

  it("deferred permission resolving after release stops the tracks (real recorder)", async () => {
    const track = { stop: vi.fn() };
    const stream = { getTracks: () => [track] } as unknown as MediaStream;
    let grant!: (s: MediaStream) => void;
    const deps: RecorderDeps = {
      getUserMedia: () => new Promise<MediaStream>((r) => (grant = r)),
      createContext: vi.fn(),
      createNode: vi.fn(),
      workletUrl: "pcm-worklet.js",
    };
    const { api } = fakeApi();
    let t = 0;
    const op = new Operation({ api, recorder: new AudioRecorder(deps), context: () => ({ vehicle: null, job: null }), now: () => t });
    op.press();
    t += 700;
    op.release();
    grant(stream);
    await flush();
    expect(track.stop).toHaveBeenCalledTimes(1);
    expect(deps.createContext).not.toHaveBeenCalled();
    expect(op.get().phase).toBe("idle");
  });

  it("a short tap before permission settles latches, and recording starts when it does", async () => {
    const s = setup({ late: true });
    s.op.press();
    s.tick(100);
    s.op.release();
    s.r.grant();
    await flush();
    expect(s.state()).toMatchObject({ phase: "recording", latched: true });
  });
});

describe("cancellation and stale results", () => {
  it("invalidates locally first, then discards and sends the server cancel", async () => {
    const s = setup();
    s.op.ask("lug nut torque");
    const seen: string[] = [];
    s.r.rec.discard.mockImplementation(() => seen.push(`discard:${s.state().phase}`));
    s.api.cancel.mockImplementation(async (id: string) => {
      seen.push(`cancel:${id}:${s.state().phase}`);
      return { request_id: id, cancelled: false };
    });
    s.op.cancel();
    expect(seen).toEqual(["discard:idle", "cancel:uuid-1:idle"]);
  });

  it("cancellation after the server committed shows the cancelled state, never the late answer", async () => {
    const s = setup();
    s.op.ask("lug nut torque");
    s.op.cancel(); // the fake server answers cancelled: false (already committed)
    s.asks[0].d.resolve(reply({ answer: "76 ft-lb." }));
    await flush();
    expect(s.state().outcome).toMatchObject({ kind: "failed", reason: "cancelled", question: { text: "lug nut torque" } });
    expect(s.onAnswer).not.toHaveBeenCalled();
    expect(s.state().retry?.text).toBe("lug nut torque");
  });

  it("a stale transcription is dropped before it can ask", async () => {
    const s = setup();
    await hold(s);
    s.op.cancel();
    expect(s.api.cancel).toHaveBeenCalledWith("uuid-1");
    s.transcribes[0].d.resolve(heard("bracket bolt torque"));
    await flush();
    expect(s.api.ask).not.toHaveBeenCalled();
    expect(s.state().outcome).toBeNull();
  });

  it("a stale operation's result is dropped and the newer one wins", async () => {
    const s = setup();
    s.op.ask("first");
    s.op.cancel();
    s.op.ask("second");
    s.asks[1].d.resolve(reply({ heard: "second", answer: "25 ft-lb." }));
    await flush();
    s.asks[0].d.resolve(reply({ heard: "first", answer: "79 ft-lb." }));
    await flush();
    const out = s.state().outcome;
    expect(out?.kind === "answer" && out.response.answer).toBe("25 ft-lb.");
    expect(s.onAnswer).toHaveBeenCalledTimes(1);
  });

  it("dispose (unmount) cancels the operation and drops its result", async () => {
    const s = setup();
    s.op.ask("q");
    s.op.dispose();
    expect(s.api.cancel).toHaveBeenCalledWith("uuid-1");
    s.asks[0].d.resolve(reply());
    await flush();
    expect(s.onAnswer).not.toHaveBeenCalled();
    s.op.ask("after");
    expect(s.api.ask).toHaveBeenCalledTimes(1);
  });
});

describe("show (reopen from History)", () => {
  const saved = { text: "front caliper bolts", context: Object.freeze({ vehicle: "Larch pickup", job: null, mode: "type" as const }) };

  it("sets the stored answer as the outcome with no request and no onAnswer", () => {
    const s = setup();
    const r = reply({ request_id: "old" });
    expect(s.op.show(saved, r)).toBe(true);
    expect(s.state().outcome).toEqual({ kind: "answer", question: saved, response: r });
    expect(s.state().phase).toBe("idle");
    expect(s.state().retry).toBeNull();
    expect(s.api.ask).not.toHaveBeenCalled();
    expect(s.onAnswer).not.toHaveBeenCalled();
  });

  it("a stored answer that did not finish keeps its question for Ask again, in its saved scope", () => {
    const s = setup();
    s.op.show(saved, reply({ verdict: "ERROR", error: { code: "internal_error", message: "x" } }));
    expect(s.state().retry).toEqual(saved);
    s.op.retry();
    expect(s.asks[0].req).toEqual({ request_id: "uuid-1", text: "front caliper bolts", vehicle: "Larch pickup", job: null });
  });

  it("does nothing while a question is in flight", async () => {
    const s = setup();
    s.op.ask("rear caliper bolts");
    expect(s.op.show(saved, reply({ request_id: "old" }))).toBe(false);
    expect(s.state().phase).toBe("asking");
    s.asks[0].d.resolve(reply({ request_id: "live" }));
    await flush();
    const out = s.state().outcome;
    expect(out?.kind === "answer" && out.response.request_id).toBe("live");
  });
});

describe("retry", () => {
  it("re-sends the saved text and context with a fresh UUID", async () => {
    const s = setup();
    s.op.ask("lug nut torque");
    s.asks[0].d.reject(new ApiError("internal_error", "Could not reach the ShopTalk backend.", 0));
    await flush();
    expect(s.state().outcome).toMatchObject({ kind: "failed", reason: "network" });
    s.ctx.vehicle = "Larch pickup";
    s.op.retry();
    expect(s.asks[1].req).toEqual({ request_id: "uuid-2", text: "lug nut torque", vehicle: "Tarn sedan", job: "front-brake-pads" });
  });

  it("a 200 ERROR keeps the question for retry", async () => {
    const s = setup();
    s.op.ask("q");
    s.asks[0].d.resolve(reply({ verdict: "ERROR", error: { code: "internal_error", message: "x" } }));
    await flush();
    expect(s.state().retry?.text).toBe("q");
  });

  it("retry while busy keeps the saved retry and shows busy until a new operation is accepted", async () => {
    const s = setup();
    s.op.ask("q");
    s.asks[0].d.reject(new ApiError("internal_error", "Request failed (500).", 500));
    await flush();
    s.op.retry();
    s.asks[1].d.reject(new ApiError("busy", "Another operation is still active.", 409));
    await flush();
    expect(s.state()).toMatchObject({ phase: "idle", busy: true, outcome: { kind: "failed", reason: "busy" } });
    expect(s.state().retry?.text).toBe("q");
    s.op.retry();
    expect(s.asks[2].req.request_id).toBe("uuid-3");
    s.asks[2].d.resolve(reply());
    await flush();
    expect(s.state()).toMatchObject({ busy: false, retry: null, outcome: { kind: "answer" } });
  });

  it("with no transcript, a busy transcription offers a fresh recording, not an Ask retry", async () => {
    const s = setup();
    await hold(s);
    s.transcribes[0].d.reject(new ApiError("busy", "Another operation is still active.", 409));
    await flush();
    expect(s.state()).toMatchObject({ busy: true, retry: null, outcome: { kind: "voice_problem", reason: "busy" } });
  });
});

describe("session mode", () => {
  const script = ["what is the lug nut torque", "what's the torque on the rear caliper bracket bolts"];

  it("an out-of-script transcript never leaves the device", async () => {
    const s = setup({ script });
    await hold(s);
    s.transcribes[0].d.resolve(heard("how much is a pizza"));
    await flush();
    expect(s.state().outcome).toEqual({ kind: "not_in_script", via: "voice" });
    expect(s.api.ask).not.toHaveBeenCalled();
  });

  it("an out-of-script typed question is never sent", () => {
    const s = setup({ script });
    s.op.ask("how much is a pizza");
    expect(s.api.ask).not.toHaveBeenCalled();
    expect(s.state().outcome).toEqual({ kind: "not_in_script", via: "type" });
  });

  it("a scripted line, or a re-say variant differing only in case and punctuation, is asked", async () => {
    const s = setup({ script });
    await hold(s);
    s.transcribes[0].d.resolve(heard("What is the lug nut torque?"));
    await flush();
    expect(s.asks[0].req.text).toBe("what is the lug nut torque");
    expect(scriptLine("What's the torque on the rear caliper bracket bolts.", script)).not.toBeNull();
    expect(scriptLine("What's the lug nut torque?", script)).not.toBeNull();
    expect(scriptLine("what is the lug nut torque on the larch", script)).toBeNull();
  });

  it("a server not_in_script refusal shows the scripted-line prompt", async () => {
    const s = setup({ script });
    s.op.ask("what is the lug nut torque");
    s.asks[0].d.reject(new ApiError("invalid_input", "Say or choose a scripted line.", 422, "not_in_script"));
    await flush();
    expect(s.state().outcome).toEqual({ kind: "not_in_script", via: "type" });
  });

  it("scriptKey maps every shared case exactly as app/catalog.py normalise does", () => {
    const raw = Object.values(KEY_CASES)[0];
    const cases = JSON.parse(raw).cases as [string, string][];
    expect(cases.length).toBeGreaterThanOrEqual(10);
    for (const [said, key] of cases) expect([said, scriptKey(said)]).toEqual([said, key]);
  });

  it("a typed match sends the catalog line's own text and keeps the worker's words for Heard", async () => {
    const lines = ["what's the torque for the spark plugs"];
    const s = setup({ script: lines });
    s.op.ask("What is the torque for the spark plugs?");
    expect(s.asks[0].req.text).toBe("what's the torque for the spark plugs");
    s.asks[0].d.reject(new ApiError("internal_error", "x", 500));
    await flush();
    expect(s.state().outcome).toMatchObject({ kind: "failed", question: { text: "What is the torque for the spark plugs?" } });
    s.op.retry();
    expect(s.asks[1].req.text).toBe("what's the torque for the spark plugs");
    expect(scriptLine("WHAT IS the torque for the spark plugs.", lines)).toBe(lines[0]);
    expect(scriptLine("what is the torque for the glow plugs", lines)).toBeNull();
  });

  it("a voice match also sends the catalog line", async () => {
    const s = setup({ script });
    await hold(s);
    s.transcribes[0].d.resolve(heard("What's the lug nut torque?"));
    await flush();
    expect(s.asks[0].req.text).toBe("what is the lug nut torque");
    expect(s.state().asking?.text).toBe("What's the lug nut torque?");
  });
});
