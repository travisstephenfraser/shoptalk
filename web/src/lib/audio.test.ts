import { describe, expect, it, vi } from "vitest";
import {
  AudioError,
  AudioRecorder,
  MAX_BYTES,
  MAX_SECONDS,
  TARGET_RATE,
  encodeWav,
  normalizeSamples,
  validateWav,
  type RecorderDeps,
} from "./audio";

const view = (b: Uint8Array) => new DataView(b.buffer, b.byteOffset, b.byteLength);
const ascii = (b: Uint8Array, at: number, n: number) => String.fromCharCode(...b.slice(at, at + n));
const tone = (n: number, amp = 0.5) => Float32Array.from({ length: n }, (_, i) => amp * Math.sin(i / 10));

/** Builds a WAV by hand so validateWav is tested against bytes encodeWav did not make. */
function rawWav(o: { rate?: number; channels?: number; bits?: number; frames?: number; lie?: number; extra?: number } = {}) {
  const { rate = 16000, channels = 1, bits = 16, frames = 100, lie = 0, extra = 0 } = o;
  const data = frames * channels * (bits / 8);
  const out = new Uint8Array(44 + data + extra);
  const v = view(out);
  out.set([82, 73, 70, 70], 0);
  v.setUint32(4, 36 + data + extra + lie, true);
  out.set([87, 65, 86, 69, 102, 109, 116, 32], 8);
  v.setUint32(16, 16, true);
  v.setUint16(20, 1, true);
  v.setUint16(22, channels, true);
  v.setUint32(24, rate, true);
  v.setUint32(28, (rate * channels * bits) / 8, true);
  v.setUint16(32, (channels * bits) / 8, true);
  v.setUint16(34, bits, true);
  out.set([100, 97, 116, 97], 36);
  v.setUint32(40, data, true);
  return out;
}

describe("constants", () => {
  it("match the backend's limits", () => {
    expect(TARGET_RATE).toBe(16000);
    expect(MAX_SECONDS).toBe(30);
    expect(MAX_BYTES).toBe(2 * 1024 * 1024);
  });
});

describe("encodeWav", () => {
  it("writes a 16 kHz mono PCM16 RIFF header", () => {
    const wav = encodeWav(tone(160));
    const v = view(wav);
    expect(wav.length).toBe(44 + 320);
    expect(ascii(wav, 0, 4)).toBe("RIFF");
    expect(v.getUint32(4, true)).toBe(wav.length - 8);
    expect(ascii(wav, 8, 8)).toBe("WAVEfmt ");
    expect(v.getUint32(16, true)).toBe(16);
    expect([v.getUint16(20, true), v.getUint16(22, true), v.getUint32(24, true), v.getUint32(28, true)]).toEqual([
      1, 1, 16000, 32000,
    ]);
    expect([v.getUint16(32, true), v.getUint16(34, true)]).toEqual([2, 16]);
    expect(ascii(wav, 36, 4)).toBe("data");
    expect(v.getUint32(40, true)).toBe(320);
  });

  it("scales, clamps and rounds samples", () => {
    const wav = encodeWav(Float32Array.of(0, 1, -1, 2, -2, 0.5, -0.5));
    const v = view(wav);
    const s = [0, 1, 2, 3, 4, 5, 6].map((i) => v.getInt16(44 + i * 2, true));
    expect(s).toEqual([0, 32767, -32768, 32767, -32768, 16384, -16384]);
  });

  it("round-trips through validateWav", () => {
    expect(validateWav(encodeWav(tone(16000)))).toEqual({ frames: 16000, seconds: 1 });
  });
});

describe("normalizeSamples", () => {
  it("passes 16 kHz audio through unchanged apart from clamping", () => {
    const out = normalizeSamples(Float32Array.of(0.25, 3, -3), 16000);
    expect(Array.from(out)).toEqual([0.25, 1, -1]);
  });

  it("resamples 48 kHz to 16 kHz", () => {
    const out = normalizeSamples(tone(4800), 48000);
    expect(out.length).toBe(1600);
  });

  it("resamples 44.1 kHz with linear interpolation and keeps a ramp monotone", () => {
    const ramp = Float32Array.from({ length: 4410 }, (_, i) => i / 4410);
    const out = normalizeSamples(ramp, 44100);
    expect(out.length).toBe(1600);
    for (let i = 1; i < out.length; i++) expect(out[i]).toBeGreaterThanOrEqual(out[i - 1]);
    expect(out[800]).toBeCloseTo(800 / 1600, 2);
  });

  it("upsamples 8 kHz", () => {
    expect(normalizeSamples(tone(800), 8000).length).toBe(1600);
  });

  it("turns NaN and Infinity into silence rather than poisoning the WAV", () => {
    const out = normalizeSamples(Float32Array.of(NaN, Infinity, -Infinity, 0.1), 16000);
    expect(Array.from(out).slice(0, 3)).toEqual([0, 0, 0]);
  });

  it("returns an empty array for empty input and rejects bad rates", () => {
    expect(normalizeSamples(new Float32Array(0), 48000).length).toBe(0);
    expect(() => normalizeSamples(tone(10), 0)).toThrow(AudioError);
    expect(() => normalizeSamples(tone(10), NaN)).toThrow(AudioError);
  });
});

describe("validateWav", () => {
  it("accepts a well-formed file, and exactly 30 s", () => {
    expect(validateWav(rawWav()).frames).toBe(100);
    expect(validateWav(rawWav({ frames: 480000 })).seconds).toBe(30);
  });

  const bad: [string, Uint8Array][] = [
    ["shorter than a header", new Uint8Array(20)],
    ["not RIFF", Object.assign(rawWav(), { 0: 0 })],
    ["wrong rate", rawWav({ rate: 44100 })],
    ["stereo", rawWav({ channels: 2 })],
    ["8-bit", rawWav({ bits: 8 })],
    ["RIFF length that lies", rawWav({ lie: 4 })],
    ["empty data", rawWav({ frames: 0 })],
    ["over 30 s", rawWav({ frames: 480001 })],
    ["trailing bytes", rawWav({ extra: 3 })],
  ];
  for (const [name, bytes] of bad) {
    it(`rejects ${name}`, () => {
      expect(() => validateWav(bytes)).toThrow(AudioError);
    });
  }

  it("rejects anything over 2 MiB before parsing", () => {
    expect(() => validateWav(new Uint8Array(MAX_BYTES + 1))).toThrow(/2 MiB|large/i);
  });
});

// --- recorder ---------------------------------------------------------------------------

function harness(sampleRate = 16000) {
  const track = { stop: vi.fn() };
  const stream = { getTracks: () => [track] } as unknown as MediaStream;
  const port: { onmessage: ((e: { data: Float32Array }) => void) | null } = { onmessage: null };
  const node = { port, connect: vi.fn(), disconnect: vi.fn() };
  const source = { connect: vi.fn(), disconnect: vi.fn() };
  const ctx = {
    sampleRate,
    close: vi.fn(async () => {}),
    resume: vi.fn(async () => {}),
    createMediaStreamSource: vi.fn(() => source),
    audioWorklet: { addModule: vi.fn(async () => {}) },
    destination: {},
  };
  let release!: (s: MediaStream) => void;
  const late = new Promise<MediaStream>((r) => (release = r));
  const deps = (mode: "now" | "late" | "denied" = "now"): RecorderDeps => ({
    getUserMedia: vi.fn(() =>
      mode === "now" ? Promise.resolve(stream) : mode === "late" ? late : Promise.reject(new DOMException("no", "NotAllowedError")),
    ),
    createContext: vi.fn(() => ctx as unknown as AudioContext),
    createNode: vi.fn(() => node as unknown as AudioWorkletNode),
    workletUrl: "pcm-worklet.js",
  });
  const feed = (samples: Float32Array) => port.onmessage!({ data: samples });
  return { track, stream, node, ctx, deps, feed, release: () => release(stream) };
}

describe("AudioRecorder", () => {
  it("records, stops tracks, and returns a valid 16 kHz WAV", async () => {
    const h = harness();
    const rec = new AudioRecorder(h.deps());
    await rec.start(() => {});
    h.feed(tone(8000));
    h.feed(tone(8000));
    const blob = await rec.stop();
    expect(blob.type).toBe("audio/wav");
    const bytes = new Uint8Array(await blob.arrayBuffer());
    expect(validateWav(bytes)).toEqual({ frames: 16000, seconds: 1 });
    expect(h.track.stop).toHaveBeenCalled();
    expect(h.ctx.close).toHaveBeenCalled();
  });

  it("resamples when the context runs at another rate", async () => {
    const h = harness(48000);
    const rec = new AudioRecorder(h.deps());
    await rec.start(() => {});
    h.feed(tone(48000));
    const bytes = new Uint8Array(await (await rec.stop()).arrayBuffer());
    expect(validateWav(bytes).frames).toBe(16000);
  });

  it("reports_levels: onLevel gets the RMS of each chunk", async () => {
    const h = harness();
    const levels: number[] = [];
    const rec = new AudioRecorder(h.deps());
    await rec.start(() => {}, (l) => levels.push(l));
    h.feed(new Float32Array(100).fill(0.5));
    h.feed(new Float32Array(100));
    h.feed(new Float32Array(100).fill(-1));
    expect(levels[0]).toBeCloseTo(0.5, 6);
    expect(levels[1]).toBe(0);
    expect(levels[2]).toBeCloseTo(1, 6);
    await rec.stop();
  });

  it("calls onLimit once at 30 s and stops collecting", async () => {
    const h = harness();
    const onLimit = vi.fn();
    const rec = new AudioRecorder(h.deps());
    await rec.start(onLimit);
    h.feed(new Float32Array(480000 - 1));
    expect(onLimit).not.toHaveBeenCalled();
    h.feed(new Float32Array(10).fill(0.1));
    h.feed(new Float32Array(1000).fill(0.1));
    expect(onLimit).toHaveBeenCalledTimes(1);
    const bytes = new Uint8Array(await (await rec.stop()).arrayBuffer());
    expect(validateWav(bytes).frames).toBe(480000);
    expect(bytes.length).toBeLessThanOrEqual(MAX_BYTES);
  });

  it("stop with no audio throws AudioError and still releases the mic", async () => {
    const h = harness();
    const rec = new AudioRecorder(h.deps());
    await rec.start(() => {});
    await expect(rec.stop()).rejects.toBeInstanceOf(AudioError);
    expect(h.track.stop).toHaveBeenCalled();
  });

  it("stop before start throws AudioError", async () => {
    const rec = new AudioRecorder(harness().deps());
    await expect(rec.stop()).rejects.toBeInstanceOf(AudioError);
  });

  it("a denied permission rejects start with AudioError", async () => {
    const h = harness();
    const rec = new AudioRecorder(h.deps("denied"));
    await expect(rec.start(() => {})).rejects.toMatchObject({ name: "AudioError" });
  });

  it("discard stops tracks and ignores later chunks", async () => {
    const h = harness();
    const levels = vi.fn();
    const rec = new AudioRecorder(h.deps());
    await rec.start(() => {}, levels);
    rec.discard();
    expect(h.track.stop).toHaveBeenCalled();
    expect(h.node.port.onmessage).toBeNull();
    await expect(rec.stop()).rejects.toBeInstanceOf(AudioError);
  });

  it("discard_after_late_permission_stops_tracks", async () => {
    const h = harness();
    const rec = new AudioRecorder(h.deps("late"));
    const started = rec.start(() => {});
    rec.discard();
    expect(h.track.stop).not.toHaveBeenCalled();
    h.release();
    await expect(started).rejects.toBeInstanceOf(AudioError);
    expect(h.track.stop).toHaveBeenCalledTimes(1);
    expect(h.ctx.audioWorklet.addModule).not.toHaveBeenCalled();
  });

  it("can record again after a stop", async () => {
    const h = harness();
    const rec = new AudioRecorder(h.deps());
    await rec.start(() => {});
    h.feed(tone(1600));
    await rec.stop();
    await rec.start(() => {});
    h.feed(tone(3200));
    expect(validateWav(new Uint8Array(await (await rec.stop()).arrayBuffer())).frames).toBe(3200);
  });
});

// --- carried from Task 10 review: restart race and stop() during the permission prompt ------

/** Per-call fakes, so a stale start's resources are distinguishable from a newer start's. */
function multiHarness() {
  type Fake = ReturnType<typeof makeOne>;
  function makeOne(deferWorklet: boolean, deferResume: boolean) {
    const track = { stop: vi.fn() };
    const stream = { getTracks: () => [track] } as unknown as MediaStream;
    const port: { onmessage: ((e: { data: Float32Array }) => void) | null } = { onmessage: null };
    const node = { port, connect: vi.fn(), disconnect: vi.fn() };
    const source = { connect: vi.fn(), disconnect: vi.fn() };
    let finishWorklet!: () => void;
    const worklet = deferWorklet ? new Promise<void>((r) => (finishWorklet = r)) : Promise.resolve();
    let finishResume!: () => void;
    const resumed = deferResume ? new Promise<void>((r) => (finishResume = r)) : Promise.resolve();
    const ctx = {
      sampleRate: 16000,
      close: vi.fn(async () => {}),
      resume: vi.fn(() => resumed),
      createMediaStreamSource: vi.fn(() => source),
      audioWorklet: { addModule: vi.fn(() => worklet) },
    };
    return { track, stream, node, ctx, finishWorklet: () => finishWorklet(), finishResume: () => finishResume() };
  }
  const made: Fake[] = [];
  const deps: RecorderDeps = {
    getUserMedia: vi.fn(async () => made[made.length - 1].stream),
    createContext: vi.fn(() => made[made.length - 1].ctx as unknown as AudioContext),
    createNode: vi.fn(() => made[made.length - 1].node as unknown as AudioWorkletNode),
    workletUrl: "pcm-worklet.js",
  };
  const next = (deferWorklet = false, deferResume = false) => {
    const f = makeOne(deferWorklet, deferResume);
    made.push(f);
    return f;
  };
  return { deps, next };
}

describe("AudioRecorder restarts", () => {
  it("a stale start's cleanup never tears down the newer start", async () => {
    const h = multiHarness();
    const rec = new AudioRecorder(h.deps);
    const a = h.next(true); // A gets the mic, then waits on the worklet
    const startedA = rec.start(() => {});
    await vi.waitFor(() => expect(a.ctx.audioWorklet.addModule).toHaveBeenCalled());
    rec.discard();
    expect(a.track.stop).toHaveBeenCalledTimes(1); // released at discard, not when the worklet settles
    expect(a.ctx.close).toHaveBeenCalledTimes(1);
    const b = h.next();
    await rec.start(() => {});
    a.finishWorklet();
    await expect(startedA).rejects.toBeInstanceOf(AudioError);
    expect(a.track.stop).toHaveBeenCalled();
    expect(a.ctx.close).toHaveBeenCalled();
    expect(b.track.stop).not.toHaveBeenCalled();
    expect(b.ctx.close).not.toHaveBeenCalled();
    b.node.port.onmessage!({ data: tone(1600) });
    expect(validateWav(new Uint8Array(await (await rec.stop()).arrayBuffer())).frames).toBe(1600);
  });

  it("stop() while the permission prompt is open discards, so the mic never opens later", async () => {
    const h = harness();
    const rec = new AudioRecorder(h.deps("late"));
    const started = rec.start(() => {});
    await expect(rec.stop()).rejects.toBeInstanceOf(AudioError);
    h.release();
    await expect(started).rejects.toBeInstanceOf(AudioError);
    expect(h.track.stop).toHaveBeenCalledTimes(1);
    expect(h.ctx.audioWorklet.addModule).not.toHaveBeenCalled();
  });

  it("stop() while the worklet loads discards that start too", async () => {
    const h = multiHarness();
    const rec = new AudioRecorder(h.deps);
    const a = h.next(true);
    const started = rec.start(() => {});
    await vi.waitFor(() => expect(a.ctx.audioWorklet.addModule).toHaveBeenCalled());
    await expect(rec.stop()).rejects.toBeInstanceOf(AudioError);
    // the mic is released by stop() itself, before the stalled worklet settles
    expect(a.track.stop).toHaveBeenCalledTimes(1);
    expect(a.ctx.close).toHaveBeenCalledTimes(1);
    a.finishWorklet();
    await expect(started).rejects.toBeInstanceOf(AudioError);
    expect(a.track.stop).toHaveBeenCalledTimes(1);
    expect(a.ctx.close).toHaveBeenCalledTimes(1);
    expect(h.deps.createNode).not.toHaveBeenCalled();
  });

  it("discard() while the worklet loads releases the mic at once", async () => {
    const h = multiHarness();
    const rec = new AudioRecorder(h.deps);
    const a = h.next(true);
    const started = rec.start(() => {});
    await vi.waitFor(() => expect(a.ctx.audioWorklet.addModule).toHaveBeenCalled());
    rec.discard();
    expect(a.track.stop).toHaveBeenCalledTimes(1);
    expect(a.ctx.close).toHaveBeenCalledTimes(1);
    a.finishWorklet();
    await expect(started).rejects.toMatchObject({ reason: "cancelled" });
    expect(a.track.stop).toHaveBeenCalledTimes(1);
    expect(h.deps.createNode).not.toHaveBeenCalled();
  });

  it("discard() while the context resumes releases the mic and node at once; the late start touches nothing newer", async () => {
    const h = multiHarness();
    const rec = new AudioRecorder(h.deps);
    const a = h.next(false, true);
    const startedA = rec.start(() => {});
    await vi.waitFor(() => expect(a.ctx.resume).toHaveBeenCalled());
    rec.discard();
    expect(a.track.stop).toHaveBeenCalledTimes(1);
    expect(a.ctx.close).toHaveBeenCalledTimes(1);
    expect(a.node.port.onmessage).toBeNull();
    expect(a.node.disconnect).toHaveBeenCalled();
    const b = h.next();
    await rec.start(() => {});
    a.finishResume();
    await expect(startedA).rejects.toMatchObject({ reason: "cancelled" });
    expect(a.track.stop).toHaveBeenCalledTimes(1);
    expect(b.track.stop).not.toHaveBeenCalled();
    expect(b.ctx.close).not.toHaveBeenCalled();
    b.node.port.onmessage!({ data: tone(1600) });
    expect(validateWav(new Uint8Array(await (await rec.stop()).arrayBuffer())).frames).toBe(1600);
  });

  it("errors carry a reason the UI can branch on", async () => {
    const denied = new AudioRecorder(harness().deps("denied"));
    await expect(denied.start(() => {})).rejects.toMatchObject({ reason: "denied" });
    const h = harness();
    const empty = new AudioRecorder(h.deps());
    await empty.start(() => {});
    await expect(empty.stop()).rejects.toMatchObject({ reason: "empty" });
    const late = harness();
    const cancelled = new AudioRecorder(late.deps("late"));
    const p = cancelled.start(() => {});
    cancelled.discard();
    late.release();
    await expect(p).rejects.toMatchObject({ reason: "cancelled" });
  });
});
