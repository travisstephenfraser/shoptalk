// Browser audio capture: 16 kHz mono PCM16 WAV, at most 30 s and 2 MiB, matching the backend's
// WAV rules (app/transcribe.py decode_wav). Original to this repo; see web/NOTICE.md.

export const TARGET_RATE = 16000;
export const MAX_SECONDS = 30;
export const MAX_BYTES = 2 * 1024 * 1024;
const MAX_FRAMES = TARGET_RATE * MAX_SECONDS;
const HEADER = 44;

/** Why capture failed: the Ask screen shows a different message for each. */
export type AudioErrorReason = "denied" | "unavailable" | "cancelled" | "empty" | "invalid" | "failed";

export class AudioError extends Error {
  readonly reason: AudioErrorReason;
  constructor(message: string, reason: AudioErrorReason = "invalid") {
    super(message);
    this.name = "AudioError";
    this.reason = reason;
  }
}

/** Clamps to [-1, 1] (non-finite becomes 0) and linearly resamples mono audio to 16 kHz. */
export function normalizeSamples(samples: Float32Array, inputRate: number): Float32Array {
  if (!Number.isFinite(inputRate) || inputRate <= 0) throw new AudioError("Invalid sample rate.");
  const clean = (x: number) => (Number.isFinite(x) ? Math.max(-1, Math.min(1, x)) : 0);
  if (inputRate === TARGET_RATE) return Float32Array.from(samples, clean);
  const length = Math.floor((samples.length * TARGET_RATE) / inputRate);
  const out = new Float32Array(length);
  const step = inputRate / TARGET_RATE;
  for (let i = 0; i < length; i++) {
    const pos = i * step;
    const lo = Math.floor(pos);
    const hi = Math.min(lo + 1, samples.length - 1);
    const a = clean(samples[lo]);
    out[i] = a + (clean(samples[hi]) - a) * (pos - lo);
  }
  return out;
}

/** Encodes 16 kHz mono float samples as a PCM16 WAV. */
export function encodeWav(samples: Float32Array): Uint8Array {
  const data = samples.length * 2;
  const out = new Uint8Array(HEADER + data);
  const v = new DataView(out.buffer);
  const tag = (at: number, s: string) => [...s].forEach((c, i) => v.setUint8(at + i, c.charCodeAt(0)));
  tag(0, "RIFF");
  v.setUint32(4, 36 + data, true);
  tag(8, "WAVEfmt ");
  v.setUint32(16, 16, true);
  v.setUint16(20, 1, true);
  v.setUint16(22, 1, true);
  v.setUint32(24, TARGET_RATE, true);
  v.setUint32(28, TARGET_RATE * 2, true);
  v.setUint16(32, 2, true);
  v.setUint16(34, 16, true);
  tag(36, "data");
  v.setUint32(40, data, true);
  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, Number.isFinite(samples[i]) ? samples[i] : 0));
    v.setInt16(HEADER + i * 2, Math.round(s < 0 ? s * 32768 : s * 32767), true);
  }
  return out;
}

/** Throws AudioError unless `bytes` is a WAV the backend will accept; returns its length. */
export function validateWav(bytes: Uint8Array): { frames: number; seconds: number } {
  if (bytes.length > MAX_BYTES) throw new AudioError("Recording is too large (over 2 MiB).");
  if (bytes.length < HEADER) throw new AudioError("Recording is not a WAV file.");
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const tag = (at: number) => String.fromCharCode(...bytes.subarray(at, at + 4));
  if (tag(0) !== "RIFF" || tag(8) !== "WAVE") throw new AudioError("Recording is not a WAV file.");
  if (v.getUint32(4, true) !== bytes.length - 8) throw new AudioError("WAV length is inconsistent.");
  let pos = 12;
  let fmt: number | null = null;
  let dataSize: number | null = null;
  while (pos + 8 <= bytes.length) {
    const name = tag(pos);
    const size = v.getUint32(pos + 4, true);
    pos += 8;
    if (pos + size > bytes.length) throw new AudioError("WAV chunk is truncated.");
    if (name === "fmt ") {
      if (fmt !== null) throw new AudioError("WAV has two fmt chunks.");
      fmt = pos;
      if (size < 16) throw new AudioError("WAV fmt chunk is too short.");
    } else if (name === "data") {
      if (dataSize !== null) throw new AudioError("WAV has two data chunks.");
      dataSize = size;
    }
    pos += size + (size % 2);
  }
  if (pos !== bytes.length || fmt === null || dataSize === null) throw new AudioError("WAV chunks are invalid.");
  const ok =
    v.getUint16(fmt, true) === 1 &&
    v.getUint16(fmt + 2, true) === 1 &&
    v.getUint32(fmt + 4, true) === TARGET_RATE &&
    v.getUint32(fmt + 8, true) === TARGET_RATE * 2 &&
    v.getUint16(fmt + 12, true) === 2 &&
    v.getUint16(fmt + 14, true) === 16;
  if (!ok) throw new AudioError("WAV must be PCM16 mono at 16 kHz.");
  const frames = dataSize / 2;
  if (!Number.isInteger(frames) || frames === 0 || frames > MAX_FRAMES) {
    throw new AudioError("Audio must be nonempty and at most 30 seconds.");
  }
  return { frames, seconds: frames / TARGET_RATE };
}

export interface RecorderDeps {
  getUserMedia: (c: MediaStreamConstraints) => Promise<MediaStream>;
  createContext: () => AudioContext;
  createNode: (ctx: AudioContext) => AudioWorkletNode;
  workletUrl: string | URL;
}

function browserDeps(): RecorderDeps {
  return {
    getUserMedia: (c) => navigator.mediaDevices.getUserMedia(c),
    createContext: () => new AudioContext({ sampleRate: TARGET_RATE }),
    createNode: (ctx) => new AudioWorkletNode(ctx, "pcm-capture", { numberOfInputs: 1, numberOfOutputs: 0 }),
    workletUrl: new URL("./pcm-worklet.js", import.meta.url),
  };
}

/** One start's resources, recorded as each is acquired so a discard can release them mid-startup. */
interface Parts {
  stream: MediaStream | null;
  ctx: AudioContext | null;
  node: AudioWorkletNode | null;
  source: MediaStreamAudioSourceNode | null;
}

export class AudioRecorder {
  private deps: RecorderDeps;
  /** The current start's resources, published the moment each is acquired. */
  private parts: Parts | null = null;
  /** True once the current start has finished: only then is there a recording to stop. */
  private ready = false;
  private chunks: Float32Array[] = [];
  private frames = 0; // at the context's rate
  private limitHit = false;
  private generation = 0; // bumped by discard() and by each start(), so stale starts bail out

  constructor(deps: RecorderDeps = browserDeps()) {
    this.deps = deps;
  }

  /** Opens the mic and begins capture. `onLimit` fires once at 30 s; `onLevel` gets each chunk's RMS.
   *
   * Each resource is recorded in this start's own `parts` as soon as it is acquired, so discard(),
   * stop() or a newer start releases it synchronously, even while this start still awaits the
   * worklet or the context. A stale start never touches `this.parts`, so it cannot affect a newer
   * recording; it only throws "cancelled" when its await returns. */
  async start(onLimit: () => void, onLevel?: (rms: number) => void): Promise<void> {
    this.release();
    const mine = ++this.generation;
    const parts: Parts = { stream: null, ctx: null, node: null, source: null };
    this.parts = parts;
    const stale = () => mine !== this.generation;
    const cancelled = () => new AudioError("Recording was cancelled.", "cancelled");
    this.chunks = [];
    this.frames = 0;
    this.limitHit = false;
    let stream: MediaStream;
    try {
      stream = await this.deps.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true } });
    } catch (e) {
      if (stale()) throw cancelled();
      throw e instanceof DOMException && e.name === "NotAllowedError"
        ? new AudioError("Microphone permission was denied.", "denied")
        : new AudioError("Could not open the microphone.", "unavailable");
    }
    if (stale()) {
      // discarded, stopped or restarted while the permission prompt was open: never published
      stopTracks(stream);
      throw cancelled();
    }
    parts.stream = stream;
    try {
      const ctx = (parts.ctx = this.deps.createContext());
      await ctx.audioWorklet.addModule(String(this.deps.workletUrl));
      if (stale()) throw cancelled();
      const rate = ctx.sampleRate;
      const node = (parts.node = this.deps.createNode(ctx));
      const source = (parts.source = ctx.createMediaStreamSource(stream));
      node.port.onmessage = (e: MessageEvent<Float32Array>) => {
        if (!stale()) this.onChunk(e.data, rate, onLimit, onLevel);
      };
      source.connect(node);
      await ctx.resume();
      if (stale()) throw cancelled();
    } catch (e) {
      // A stale start's parts were already released by whoever made it stale. Otherwise this start
      // failed while current: release its own parts now.
      if (!stale()) this.discard();
      throw e instanceof AudioError ? e : new AudioError("Could not start audio capture.", "unavailable");
    }
    this.ready = true;
  }

  private onChunk(data: Float32Array, rate: number, onLimit: () => void, onLevel?: (rms: number) => void) {
    if (this.limitHit) return;
    if (onLevel && data.length) {
      let sum = 0;
      for (let i = 0; i < data.length; i++) sum += data[i] * data[i];
      onLevel(Math.sqrt(sum / data.length));
    }
    this.chunks.push(data);
    this.frames += data.length;
    if (this.frames / rate >= MAX_SECONDS) {
      this.limitHit = true;
      onLimit();
    }
  }

  /** Ends capture, releases the mic and returns the WAV. */
  async stop(): Promise<Blob> {
    const ctx = this.ready ? this.parts?.ctx : null;
    if (!ctx) {
      // Nothing is recording yet (a start may still await permission or the worklet): discard it,
      // so the mic does not open later with nobody holding it.
      this.discard();
      throw new AudioError("No recording in progress.", "cancelled");
    }
    const chunks = this.chunks;
    this.chunks = [];
    this.release();
    const all = new Float32Array(chunks.reduce((n, c) => n + c.length, 0));
    let at = 0;
    for (const c of chunks) {
      all.set(c, at);
      at += c.length;
    }
    const samples = normalizeSamples(all, ctx.sampleRate).subarray(0, MAX_FRAMES);
    if (samples.length === 0) throw new AudioError("No audio was captured.", "empty");
    const wav = encodeWav(samples);
    validateWav(wav);
    return new Blob([wav as BlobPart], { type: "audio/wav" });
  }

  /** Abandons the recording. Safe at any time, including while the permission prompt is open. */
  discard(): void {
    this.generation++;
    this.chunks = [];
    this.release();
  }

  private release() {
    if (this.parts) teardown(this.parts);
    this.parts = null;
    this.ready = false;
  }
}

function stopTracks(stream: MediaStream | null) {
  stream?.getTracks().forEach((t) => t.stop());
}

/** Disconnects and closes exactly the resources it is given, once: each is cleared as it goes. */
function teardown(parts: Parts) {
  const { stream, ctx, node, source } = parts;
  parts.stream = parts.ctx = parts.node = parts.source = null;
  if (node) node.port.onmessage = null;
  try {
    source?.disconnect();
    node?.disconnect();
  } catch {
    /* already disconnected */
  }
  stopTracks(stream);
  void ctx?.close().catch(() => {});
}
