import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import { tick } from "svelte";
import PushToTalk from "./PushToTalk.svelte";
import { Operation } from "../lib/operation";

afterEach(() => cleanup());

async function flush() {
  for (let i = 0; i < 8; i++) {
    await Promise.resolve();
    await tick();
  }
}

/** The real Ask operation behind the compiled control, over a fake recorder and API. */
function setup() {
  const limits: (() => void)[] = [];
  const recorder = {
    start: vi.fn(async (onLimit: () => void) => void limits.push(onLimit)),
    stop: vi.fn(async () => new Blob(["RIFF"], { type: "audio/wav" })),
    discard: vi.fn(),
  };
  const api = {
    ask: vi.fn(() => new Promise<never>(() => {})),
    transcribe: vi.fn(() => new Promise<never>(() => {})),
    cancel: vi.fn(async (id: string) => ({ request_id: id, cancelled: false })),
  };
  const clock = { t: 0 };
  const op = new Operation({ api, recorder, context: () => ({ vehicle: null, job: null }), now: () => clock.t });
  render(PushToTalk, {
    props: {
      phase: "idle",
      onPress: () => op.press(),
      onRelease: () => op.release(),
      onCancel: () => op.pointerCancel(),
      onLost: () => op.captureLost(),
    },
  });
  const button = screen.getByRole("button", { name: /hold to ask/i });
  return { op, recorder, api, clock, limits, button };
}

describe("PushToTalk keyboard hold", () => {
  it("holding Space and tabbing away cancels the recording; nothing is transcribed", async () => {
    const s = setup();
    await fireEvent.keyDown(s.button, { key: " " });
    await flush();
    expect(s.op.get().phase).toBe("recording");
    s.clock.t += 800;
    await fireEvent.blur(s.button); // focus moved on while Space is still down
    await flush();
    expect(s.recorder.discard).toHaveBeenCalled();
    expect(s.op.get().phase).toBe("idle");
    await fireEvent.keyUp(document.body, { key: " " }); // the release lands elsewhere
    s.limits[0]?.(); // the 30 s limit would have sent the clip
    await flush();
    expect(s.recorder.stop).not.toHaveBeenCalled();
    expect(s.api.transcribe).not.toHaveBeenCalled();
  });

  it("a keyboard tap that latched the mic keeps recording when focus moves", async () => {
    const s = setup();
    await fireEvent.keyDown(s.button, { key: " " });
    await flush();
    s.clock.t += 100;
    await fireEvent.keyUp(s.button, { key: " " });
    await flush();
    expect(s.op.get()).toMatchObject({ phase: "recording", latched: true });
    await fireEvent.blur(s.button);
    await flush();
    expect(s.recorder.discard).not.toHaveBeenCalled();
    expect(s.op.get().phase).toBe("recording");
  });
});
