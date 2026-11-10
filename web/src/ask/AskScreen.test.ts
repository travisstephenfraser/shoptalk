import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import { tick } from "svelte";
import Shell from "../Shell.svelte";
import type { ShellApi } from "../shell";
import { ApiError } from "../lib/api";
import { AudioRecorder, type RecorderDeps } from "../lib/audio";
import { createSession } from "../lib/session";
import type {
  AskRequest, AskResponse, CancelResponse, ModeResponse, ScriptResponse, VehiclesResponse, VocabularyResponse,
  WebTranscriptionResponse,
} from "../lib/types";

const FIXTURES = import.meta.glob("../../../tests/fixtures/web/*.json", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
const fx = <T>(name: string): T => JSON.parse(FIXTURES[`../../../tests/fixtures/web/${name}.json`]);

afterEach(cleanup);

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

const PASS = fx<AskResponse>("ask-pass");
const heard = (text: string, no_speech = false): WebTranscriptionResponse => ({ request_id: "t", heard: text, no_speech, timings_ms: {} });

function fakeApi(mode: ModeResponse["mode"] = "team") {
  const asks: { req: AskRequest; d: Deferred<AskResponse> }[] = [];
  const transcribes: { id: string; d: Deferred<WebTranscriptionResponse> }[] = [];
  const api = {
    mode: vi.fn(async (): Promise<ModeResponse> => ({ mode })),
    vehicles: vi.fn(async (): Promise<VehiclesResponse> => fx("vehicles")),
    vocabulary: vi.fn(async (): Promise<VocabularyResponse> => fx("vocabulary")),
    script: vi.fn(async (): Promise<ScriptResponse> => fx("script")),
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

/** Real AudioRecorder over fake media: `feed` pushes samples, `grant` settles a late permission. */
function mic(o: { late?: boolean; denied?: boolean } = {}) {
  const track = { stop: vi.fn() };
  const stream = { getTracks: () => [track] } as unknown as MediaStream;
  const port: { onmessage: ((e: { data: Float32Array }) => void) | null } = { onmessage: null };
  const ctx = {
    sampleRate: 16000,
    close: vi.fn(async () => {}),
    resume: vi.fn(async () => {}),
    createMediaStreamSource: vi.fn(() => ({ connect: vi.fn(), disconnect: vi.fn() })),
    audioWorklet: { addModule: vi.fn(async () => {}) },
  };
  let grant!: () => void;
  const deps: RecorderDeps = {
    getUserMedia: vi.fn(() => {
      if (o.denied) return Promise.reject(new DOMException("no", "NotAllowedError"));
      if (o.late) return new Promise<MediaStream>((r) => (grant = () => r(stream)));
      return Promise.resolve(stream);
    }),
    createContext: vi.fn(() => ctx as unknown as AudioContext),
    createNode: vi.fn(() => ({ port, connect: vi.fn(), disconnect: vi.fn() }) as unknown as AudioWorkletNode),
    workletUrl: "pcm-worklet.js",
  };
  const feed = (n: number) => port.onmessage!({ data: new Float32Array(n).fill(0.2) });
  return { recorder: new AudioRecorder(deps), track, deps, feed, grant: () => grant() };
}

async function mount(o: { mode?: ModeResponse["mode"]; mic?: ReturnType<typeof mic>; vehicle?: string | null } = {}) {
  const f = fakeApi(o.mode);
  const m = o.mic ?? mic();
  const session = createSession(null);
  if (o.vehicle !== null) session.setVehicle(o.vehicle ?? "Tarn sedan");
  let t = 0;
  let n = 0;
  // The Ask screen runs inside the app shell, which owns the header and its vehicle chip.
  const r = render(Shell, {
    props: { api: f.api as unknown as ShellApi, recorder: m.recorder, session, now: () => t, uuid: () => `uuid-${++n}` },
  });
  await flush();
  return { ...f, ...r, m, session, tick: (ms: number) => (t += ms), el: r.container };
}
type Screen = Awaited<ReturnType<typeof mount>>;

const ptt = () => screen.getByRole("button", { name: /hold to ask|release to ask|tap to send/i });
const answerRegion = (el: Element) => el.querySelector('section[aria-label="Answer"]');
const text = (el: Element | null) => el?.textContent ?? "";

/** Press, record a second of audio, hold past 300 ms and release. */
async function say(s: Screen, ms = 800) {
  await fireEvent.pointerDown(ptt());
  await flush();
  s.m.feed(16000);
  s.tick(ms);
  await fireEvent.pointerUp(ptt());
  await fireEvent.lostPointerCapture(ptt());
  await flush();
}
async function chooseVehicle(name: string) {
  await fireEvent.click(screen.getByRole("button", { name: /^Vehicle:/ }));
  await fireEvent.click(screen.getByRole("option", { name }));
  await flush();
}
async function typeAndSend(s: Screen, value: string) {
  if (!screen.queryByRole("textbox")) {
    await fireEvent.click(screen.getByRole("button", { name: "Type" }));
    await flush();
  }
  await fireEvent.input(screen.getByRole("textbox"), { target: { value } });
  await fireEvent.click(screen.getByRole("button", { name: "Send" }));
  await flush();
  return s;
}

describe("voice", () => {
  it("shows Hold to ask, then Release to ask while recording", async () => {
    await mount();
    expect(text(ptt())).toMatch(/Hold to ask/);
    await fireEvent.pointerDown(ptt());
    await flush();
    expect(text(ptt())).toMatch(/Release to ask/);
    expect(ptt().classList.contains("is-live")).toBe(true);
  });

  it("no_speech and an empty successful transcript show TooLoud with zero ask calls", async () => {
    for (const r of [heard("", true), heard("  ")]) {
      const s = await mount();
      await say(s);
      s.transcribes[0].d.resolve(r);
      await flush();
      expect(screen.getByText("It's loud in here.")).toBeTruthy();
      expect(screen.getByRole("button", { name: "Type it instead" })).toBeTruthy();
      expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
      expect(s.api.ask).not.toHaveBeenCalled();
      expect(screen.queryByRole("textbox")).toBeNull(); // never switches modes on its own
      await fireEvent.click(screen.getByRole("button", { name: "Type it instead" }));
      await flush();
      expect(screen.getByRole("textbox")).toBeTruthy();
      cleanup();
    }
  });

  it("denied permission, unavailable model and transport failure show their own messages", async () => {
    const seen: string[] = [];
    const denied = await mount({ mic: mic({ denied: true }) });
    await fireEvent.pointerDown(ptt());
    await flush();
    seen.push(text(denied.el.querySelector(".voice-problem")));
    expect(screen.getByText(/microphone is blocked/i)).toBeTruthy();
    cleanup();

    for (const err of [
      new ApiError("configuration_required", "Provision the approved base.en file.", 503),
      new ApiError("internal_error", "Could not reach the ShopTalk backend.", 0),
    ]) {
      const s = await mount();
      await say(s);
      s.transcribes[0].d.reject(err);
      await flush();
      seen.push(text(s.el.querySelector(".voice-problem")));
      expect(s.api.ask).not.toHaveBeenCalled();
      cleanup();
    }
    expect(seen[1]).toMatch(/Voice isn't set up/);
    expect(seen[2]).toMatch(/Couldn't reach ShopTalk/);
    expect(new Set(seen).size).toBe(3);
  });

  it("a chip change from Tarn to Larch during transcription still asks with Tarn", async () => {
    const s = await mount();
    await say(s);
    await chooseVehicle("Larch pickup");
    s.transcribes[0].d.resolve(heard("how tight do the front caliper bracket bolts go"));
    await flush();
    expect(s.asks[0].req.vehicle).toBe("Tarn sedan");
  });

  it("a late Tarn response after switching renders with Tarn sedan, while the chip says Larch", async () => {
    const s = await mount();
    await typeAndSend(s, "how tight do the front caliper bracket bolts go");
    await chooseVehicle("Larch pickup");
    s.asks[0].d.resolve(PASS);
    await flush();
    expect(text(answerRegion(s.el))).toContain("Tarn sedan");
    expect(text(answerRegion(s.el))).not.toContain("Larch pickup");
    expect(text(screen.getByRole("button", { name: /^Vehicle:/ }))).toContain("Larch pickup");
    // history keeps the saved scope and the source vehicle
    expect(s.session.get().history[0]).toMatchObject({ question: { context: { vehicle: "Tarn sedan" } }, sourceVehicle: "Tarn sedan" });
  });

  it("deferred permission resolving after release stops the tracks", async () => {
    const m = mic({ late: true });
    const s = await mount({ mic: m });
    await fireEvent.pointerDown(ptt());
    s.tick(900);
    await fireEvent.pointerUp(ptt());
    m.grant();
    await flush();
    expect(m.track.stop).toHaveBeenCalledTimes(1);
    expect(m.deps.createContext).not.toHaveBeenCalled();
    expect(s.api.transcribe).not.toHaveBeenCalled();
  });

  it("limit and release racing send once", async () => {
    const s = await mount();
    await fireEvent.pointerDown(ptt());
    await flush();
    s.tick(30_000);
    s.m.feed(16000 * 30); // the 30 s limit fires
    await fireEvent.pointerUp(ptt());
    await flush();
    expect(s.api.transcribe).toHaveBeenCalledTimes(1);
  });

  it("the normal capture loss after pointerup does not cancel", async () => {
    const s = await mount();
    await say(s);
    expect(s.api.transcribe).toHaveBeenCalledTimes(1);
    expect(s.api.cancel).not.toHaveBeenCalled();
    expect(s.m.track.stop).toHaveBeenCalledTimes(1);
  });

  it("a short tap latches; the next tap sends", async () => {
    const s = await mount();
    await fireEvent.pointerDown(ptt());
    await flush();
    s.tick(100);
    await fireEvent.pointerUp(ptt());
    await fireEvent.lostPointerCapture(ptt());
    await flush();
    expect(text(ptt())).toMatch(/Tap to send/);
    s.m.feed(8000);
    await fireEvent.pointerDown(ptt());
    await fireEvent.pointerUp(ptt());
    await flush();
    expect(s.api.transcribe).toHaveBeenCalledTimes(1);
  });

  it("pointercancel while holding discards and sends nothing", async () => {
    const s = await mount();
    await fireEvent.pointerDown(ptt());
    await flush();
    s.m.feed(16000);
    await fireEvent.pointerCancel(ptt());
    await fireEvent.pointerUp(ptt());
    await flush();
    expect(s.m.track.stop).toHaveBeenCalled();
    expect(s.api.transcribe).not.toHaveBeenCalled();
  });

  it("switching to Type while recording cancels the recording", async () => {
    const s = await mount();
    await fireEvent.pointerDown(ptt());
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Type" }));
    await flush();
    expect(s.m.track.stop).toHaveBeenCalled();
    expect(s.api.transcribe).not.toHaveBeenCalled();
  });

  it("switching Voice/Type during transcription neither cancels nor shows an outage", async () => {
    const s = await mount();
    await say(s);
    await fireEvent.click(screen.getByRole("button", { name: "Type" }));
    await flush();
    expect(s.api.cancel).not.toHaveBeenCalled();
    expect(screen.queryByText("Couldn't reach the answer service")).toBeNull();
    s.transcribes[0].d.resolve(heard("how tight do the front caliper bracket bolts go"));
    await flush();
    expect(s.api.ask).toHaveBeenCalledTimes(1);
    s.asks[0].d.resolve(PASS);
    await flush();
    expect(text(answerRegion(s.el))).toContain("Tarn sedan");
  });

  it("switching Voice/Type while asking neither cancels nor shows an outage", async () => {
    const s = await mount();
    await typeAndSend(s, "lug nut torque");
    await fireEvent.click(screen.getByRole("button", { name: "Voice" }));
    await flush();
    expect(s.api.cancel).not.toHaveBeenCalled();
    expect(screen.queryByText("Couldn't reach the answer service")).toBeNull();
    s.asks[0].d.resolve(PASS);
    await flush();
    expect(answerRegion(s.el)).toBeTruthy();
    expect(screen.queryByText("Couldn't reach the answer service")).toBeNull();
  });

  it("a busy transcription is not shown as an outage", async () => {
    const s = await mount();
    await say(s);
    s.transcribes[0].d.reject(new ApiError("busy", "Another operation is still active.", 409));
    await flush();
    const box = s.el.querySelector(".voice-problem")!;
    expect(text(box)).toMatch(/still finishing another question/);
    expect(box.classList.contains("is-outage")).toBe(false);
  });

  it("unmount cancels an in-flight question", async () => {
    const s = await mount();
    await typeAndSend(s, "lug nut torque");
    s.unmount();
    expect(s.api.cancel).toHaveBeenCalledWith("uuid-1");
  });
});

describe("cancel, stale and retry", () => {
  it("cancellation after the server committed shows the cancelled state", async () => {
    const s = await mount();
    await typeAndSend(s, "lug nut torque");
    await fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await flush();
    expect(s.api.cancel).toHaveBeenCalledWith("uuid-1");
    s.asks[0].d.resolve({ ...PASS, answer: "76 ft-lb." });
    await flush();
    expect(screen.getByText("Couldn't reach the answer service")).toBeTruthy();
    expect(text(answerRegion(s.el))).toContain('"lug nut torque"');
    expect(text(s.el)).not.toContain("76 ft-lb");
    expect(s.session.get().history).toEqual([]);
  });

  it("a stale operation's result is dropped", async () => {
    const s = await mount();
    await typeAndSend(s, "first question");
    await fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await flush();
    await typeAndSend(s, "second question");
    s.asks[1].d.resolve({ ...PASS, heard: "second question", answer: "25 ft-lb." });
    await flush();
    s.asks[0].d.resolve({ ...PASS, heard: "first question", answer: "79 ft-lb." });
    await flush();
    expect(text(answerRegion(s.el))).toContain("25 ft-lb");
    expect(text(s.el)).not.toContain("79 ft-lb");
    expect(s.session.get().history.length).toBe(1);
  });

  it("retry while busy waits, keeping the question, until a new operation is accepted", async () => {
    const s = await mount();
    await typeAndSend(s, "lug nut torque");
    s.asks[0].d.reject(new ApiError("internal_error", "Could not reach the ShopTalk backend.", 0));
    await flush();
    await fireEvent.click(screen.getByRole("button", { name: "Ask again" }));
    await flush();
    s.asks[1].d.reject(new ApiError("busy", "Another operation is still active.", 409));
    await flush();
    expect(screen.getByText(/still finishing another question/)).toBeTruthy();
    expect(text(answerRegion(s.el))).toContain('"lug nut torque"');
    await fireEvent.click(screen.getByRole("button", { name: "Ask again" }));
    await flush();
    expect(s.asks.map((a) => a.req.request_id)).toEqual(["uuid-1", "uuid-2", "uuid-3"]);
    expect(s.asks[2].req).toMatchObject({ text: "lug nut torque", vehicle: "Tarn sedan" });
    s.asks[2].d.resolve(PASS);
    await flush();
    expect(screen.queryByText(/still finishing another question/)).toBeNull();
    expect(screen.queryByText("Couldn't reach the answer service")).toBeNull();
  });

  it("a chooser tile sets the vehicle and re-asks with it", async () => {
    const s = await mount({ vehicle: null });
    await typeAndSend(s, "how tight do the front caliper bracket bolts go");
    s.asks[0].d.resolve(fx<AskResponse>("ask-candidates"));
    await flush();
    expect(screen.getByText("Which vehicle are you on?")).toBeTruthy();
    await fireEvent.click(screen.getByRole("button", { name: /Larch pickup · 5\. Fit/ }));
    await flush();
    expect(s.asks[1].req).toMatchObject({ text: "how tight do the front caliper bracket bolts go", vehicle: "Larch pickup" });
    expect(s.session.get().vehicle).toBe("Larch pickup");
  });
});

describe("session mode", () => {
  it("out-of-script transcripts never call ask and ask for the scripted line again", async () => {
    const s = await mount({ mode: "session" });
    expect(screen.getByText("Pilot session · scripted")).toBeTruthy();
    await say(s);
    s.transcribes[0].d.resolve(heard("how much does a pizza cost"));
    await flush();
    expect(s.api.ask).not.toHaveBeenCalled();
    expect(screen.getByText("Say the scripted line again")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Type it instead" })).toBeTruthy();
  });

  it("typed input offers the catalog lines as choices, and only those are sent", async () => {
    const s = await mount({ mode: "session" });
    await fireEvent.click(screen.getByRole("button", { name: "Type" }));
    await flush();
    const script = fx<ScriptResponse>("script");
    for (const line of script.questions) expect(screen.getByRole("button", { name: line.text })).toBeTruthy();
    await typeAndSend(s, "how much does a pizza cost");
    expect(s.api.ask).not.toHaveBeenCalled();
    await fireEvent.click(screen.getByRole("button", { name: "what is the lug nut torque" }));
    await fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await flush();
    expect(s.asks[0].req.text).toBe("what is the lug nut torque");
  });

  it("a server refusal of a transcript is described accurately", async () => {
    const s = await mount({ mode: "session" });
    await say(s);
    s.transcribes[0].d.reject(new ApiError("invalid_input", "Say or choose a scripted line.", 422, "not_in_script"));
    await flush();
    expect(screen.getByText("Say the scripted line again")).toBeTruthy();
    expect(text(s.el)).toContain("That wasn't one of the scripted lines.");
    expect(text(s.el)).not.toContain("stayed on this device");
  });

  it("session mode's typed field asks for a scripted line, not free text", async () => {
    await mount({ mode: "session" });
    await fireEvent.click(screen.getByRole("button", { name: "Type" }));
    await flush();
    const field = screen.getByRole("textbox") as HTMLInputElement;
    expect(field.placeholder).toMatch(/scripted line/i);
    expect(field.placeholder).not.toBe("bracket bolt torque");
  });

  it("team mode does not fetch the script", async () => {
    const s = await mount();
    expect(screen.getByText("Team mode")).toBeTruthy();
    expect(s.api.script).not.toHaveBeenCalled();
  });
});

describe("type mode and the vehicle chip", () => {
  it("type mode shows up to four vocabulary chips, narrowed by the word being typed", async () => {
    const s = await mount();
    await fireEvent.click(screen.getByRole("button", { name: "Type" }));
    await flush();
    const chips = () => [...s.el.querySelectorAll(".st-chips .st-chip")].map((c) => text(c).trim());
    expect(chips().length).toBe(4);
    await fireEvent.input(screen.getByRole("textbox"), { target: { value: "front br" } });
    await flush();
    expect(chips()).toEqual(["bracket", "brake"]);
    await fireEvent.click(screen.getByRole("button", { name: "bracket" }));
    await flush();
    expect((screen.getByRole("textbox") as HTMLInputElement).value).toBe("front bracket ");
  });

  it("the mode is remembered in the session", async () => {
    const s = await mount();
    await fireEvent.click(screen.getByRole("button", { name: "Type" }));
    await flush();
    expect(s.session.get().mode).toBe("type");
  });

  it("the vehicle chip lists vehicles() plus Any vehicle", async () => {
    const s = await mount();
    const chip = screen.getByRole("button", { name: /^Vehicle:/ });
    expect(chip.classList.contains("st-vehicle")).toBe(true);
    await fireEvent.click(chip);
    const options = screen.getAllByRole("option").map((o) => text(o).trim());
    expect(options).toEqual(["Larch pickup", "Tarn sedan", "Any vehicle"]);
    await fireEvent.click(screen.getByRole("option", { name: "Any vehicle" }));
    await flush();
    expect(s.session.get().vehicle).toBeNull();
    const unset = screen.getByRole("button", { name: /^Vehicle:/ });
    expect(unset.classList.contains("is-unset")).toBe(true);
    expect(text(unset)).toContain("Any vehicle");
  });
});
