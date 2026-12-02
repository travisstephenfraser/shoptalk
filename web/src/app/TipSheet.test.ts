import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/svelte";
import { tick } from "svelte";
import TipSheet from "./TipSheet.svelte";
import { ApiError } from "../lib/api";
import type { DocSummary, Post, TipRequest, WebTranscriptionResponse } from "../lib/types";

const FIXTURES = import.meta.glob("../../../tests/fixtures/web/*.json", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
const fx = <T>(name: string): T => JSON.parse(FIXTURES[`../../../tests/fixtures/web/${name}.json`]);

afterEach(cleanup);

async function flush() {
  for (let i = 0; i < 10; i++) {
    await Promise.resolve();
    await tick();
  }
}
const DOCS = fx<{ documents: DocSummary[] }>("docs").documents;
const TIP = fx<Post>("tip");

function show(o: { vehicle?: string | null } = {}) {
  let n = 0;
  const clock = { t: 0 };
  let transcribed!: (r: WebTranscriptionResponse) => void;
  const api = {
    vehicles: vi.fn(async () => ({ vehicles: ["Larch pickup", "Tarn sedan"] })),
    createTip: vi.fn(async (_b: TipRequest) => TIP),
    transcribe: vi.fn(() => new Promise<WebTranscriptionResponse>((r) => (transcribed = r))),
    cancel: vi.fn(async (id: string) => ({ request_id: id, cancelled: false })),
  };
  const recorder = { start: vi.fn(async () => {}), stop: vi.fn(async () => new Blob(["RIFF"])), discard: vi.fn() };
  const h = { onSaved: vi.fn(), onCancel: vi.fn(), onSignedOut: vi.fn() };
  const r = render(TipSheet, {
    props: { api, recorder, docs: DOCS, vehicle: o.vehicle ?? null, now: () => clock.t, uuid: () => `k-${++n}`, ...h },
  });
  return { ...r, ...h, api, recorder, clock, heard: (t: string) => transcribed({ request_id: "t", heard: t, no_speech: false, timings_ms: {} }) };
}
const save = () => screen.getByRole("button", { name: "Save tip" }) as HTMLButtonElement;
const vehicleGroup = () => screen.getByRole("group", { name: "Which vehicle is it for?" });
const pickVehicle = (name: string) => fireEvent.click(within(vehicleGroup()).getByRole("button", { name }));
const type = (t: string) => fireEvent.input(screen.getByRole("textbox", { name: "Your tip" }), { target: { value: t } });

describe("TipSheet", () => {
  it("Save waits for both the tip and a vehicle", async () => {
    show();
    await flush();
    expect(save().disabled).toBe(true);
    await type("Back the rear slide pins out by hand first.");
    expect(save().disabled).toBe(true);
    await pickVehicle("Tarn sedan");
    expect(save().disabled).toBe(false);
  });

  it("saves the typed tip with the vehicle and the job, and hands back the post", async () => {
    const s = show();
    await flush();
    await type("  Back the rear slide pins out by hand first.  ");
    await pickVehicle("Tarn sedan");
    await fireEvent.change(screen.getByLabelText("Which job? (optional)"), { target: { value: "rear-brake-pads" } });
    await fireEvent.click(save());
    await flush();
    expect(s.api.createTip).toHaveBeenCalledWith({
      text: "Back the rear slide pins out by hand first.", vehicle: "Tarn sedan", job: "rear-brake-pads", system: null, idempotency_key: "k-1",
    });
    expect(s.onSaved).toHaveBeenCalledWith(TIP);
  });

  it("All vehicles sends no vehicle, and offers only the shop-wide jobs (never the OSHA bulletin)", async () => {
    const s = show();
    await flush();
    await type("Chock the wheels before you lift.");
    await pickVehicle("All vehicles");
    const options = [...(screen.getByLabelText("Which job? (optional)") as HTMLSelectElement).options].map((o) => o.value);
    expect(options[0]).toBe("");
    expect(options.slice(1).sort()).toEqual(["lift-operation", "shop-safety", "shop-waste"]);
    await fireEvent.click(save());
    await flush();
    expect(s.api.createTip.mock.calls[0][0]).toMatchObject({ vehicle: null, job: null });
  });

  it("a job that no longer fits a changed vehicle is cleared", async () => {
    const s = show();
    await flush();
    await type("x");
    await pickVehicle("Tarn sedan");
    await fireEvent.change(screen.getByLabelText("Which job? (optional)"), { target: { value: "rear-brake-pads" } });
    await pickVehicle("Larch pickup");
    await flush();
    await fireEvent.click(save());
    await flush();
    expect(s.api.createTip.mock.calls[0][0]).toMatchObject({ vehicle: "Larch pickup", job: null });
  });

  it("Ask's vehicle is chosen already", async () => {
    show({ vehicle: "Larch pickup" });
    await flush();
    expect(within(vehicleGroup()).getByRole("button", { name: "Larch pickup" }).getAttribute("aria-pressed")).toBe("true");
  });

  it("the mic writes what was said into the field and saves nothing", async () => {
    const s = show();
    await flush();
    const mic = screen.getByRole("button", { name: "Hold to say your tip" });
    await fireEvent.pointerDown(mic);
    await flush();
    s.clock.t += 800;
    await fireEvent.pointerUp(mic);
    await flush();
    expect(s.api.transcribe).toHaveBeenCalledTimes(1);
    s.heard("torque the slide pins to spec by hand first");
    await flush();
    expect((screen.getByRole("textbox", { name: "Your tip" }) as HTMLTextAreaElement).value).toBe("torque the slide pins to spec by hand first");
    expect(s.api.createTip).not.toHaveBeenCalled();
  });

  it("a retry of the same draft reuses its key; a changed draft gets a new one", async () => {
    const s = show();
    s.api.createTip.mockRejectedValueOnce(new Error("down")).mockRejectedValueOnce(new Error("down"));
    await flush();
    await type("one");
    await pickVehicle("Tarn sedan");
    await fireEvent.click(save());
    await flush();
    expect(screen.getByRole("alert").textContent).toBe("Couldn't save your tip. Try again.");
    await fireEvent.click(save());
    await flush();
    await type("two");
    await fireEvent.click(save());
    await flush();
    expect(s.api.createTip.mock.calls.map((c) => c[0].idempotency_key)).toEqual(["k-1", "k-1", "k-2"]);
  });

  it("signed out hands back to the shell; a scripted session says tips aren't taken", async () => {
    const s = show();
    s.api.createTip
      .mockRejectedValueOnce(new ApiError("unauthorized", "x", 401))
      .mockRejectedValueOnce(new ApiError("invalid_input", "x", 422, "not_in_script"));
    await flush();
    await type("x");
    await pickVehicle("Tarn sedan");
    await fireEvent.click(save());
    await flush();
    expect(s.onSignedOut).toHaveBeenCalledTimes(1);
    await fireEvent.click(save());
    await flush();
    expect(screen.getByRole("alert").textContent).toBe("Tips aren't part of a scripted session.");
  });

  it("Cancel saves nothing", async () => {
    const s = show();
    await fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(s.onCancel).toHaveBeenCalled();
    expect(s.api.createTip).not.toHaveBeenCalled();
  });
});
