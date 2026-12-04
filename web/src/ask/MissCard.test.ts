import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/svelte";
import MissCard from "./MissCard.svelte";

afterEach(cleanup);

function show(extra: Record<string, unknown> = {}) {
  const handlers = { onSend: vi.fn(), onDismiss: vi.fn(), onReopen: vi.fn(), onOpenRelated: vi.fn(), onBrowseDocs: vi.fn() };
  const r = render(MissCard, { props: { text: "rear wheel bearing nut torque", ...handlers, ...extra } });
  return { ...r, ...handlers, el: r.container };
}

describe("MissCard", () => {
  it("shows the question as a sentence, says it is not in the manuals, and sends it unchanged", async () => {
    const h = show();
    expect(screen.getByText("Rear wheel bearing nut torque?")).toBeTruthy();
    expect(screen.getByText("Not in the manuals")).toBeTruthy();
    await fireEvent.click(screen.getByText("Send to the shop"));
    expect(h.onSend).toHaveBeenCalledWith("rear wheel bearing nut torque");
  });

  it("the pencil edits the question in place, and Send sends the edit", async () => {
    const h = show();
    await fireEvent.click(screen.getByLabelText("Edit your question"));
    const field = screen.getByLabelText("Your question") as HTMLTextAreaElement;
    await fireEvent.input(field, { target: { value: "rear hub nut torque on the Tarn" } });
    await fireEvent.click(screen.getByLabelText("Done editing"));
    expect(screen.getByText("Rear hub nut torque on the Tarn?")).toBeTruthy();
    await fireEvent.click(screen.getByText("Send to the shop"));
    expect(h.onSend).toHaveBeenCalledWith("rear hub nut torque on the Tarn");
  });

  it("an emptied edit falls back to the question before the edit", async () => {
    show();
    await fireEvent.click(screen.getByLabelText("Edit your question"));
    await fireEvent.input(screen.getByLabelText("Your question"), { target: { value: "   " } });
    await fireEvent.click(screen.getByLabelText("Done editing"));
    expect(screen.getByText("Rear wheel bearing nut torque?")).toBeTruthy();
  });

  it("a scripted session cannot edit the line", () => {
    show({ editable: false });
    expect(screen.queryByLabelText("Edit your question")).toBeNull();
  });

  it("Cancel dismisses; a dismissed card says nobody saw it and can still be sent", async () => {
    const h = show();
    await fireEvent.click(screen.getByText("Cancel"));
    expect(h.onDismiss).toHaveBeenCalledTimes(1);
    cleanup();
    const d = show({ dismissed: true });
    expect(screen.getByText("Not sent. Nobody else saw it.")).toBeTruthy();
    expect(screen.queryByText("Send to the shop")).toBeNull();
    await fireEvent.click(screen.getByText("Send it to the shop after all"));
    expect(d.onReopen).toHaveBeenCalledTimes(1);
  });

  it("while sending, the button is disabled and says so", () => {
    show({ busy: true });
    const b = screen.getByText("Sending…") as HTMLButtonElement;
    expect(b.disabled).toBe(true);
  });

  it("a related question links to its post, and the docs link browses", async () => {
    const h = show({ related: { post_id: 4 } });
    await fireEvent.click(screen.getByText("A related question is already on the board"));
    expect(h.onOpenRelated).toHaveBeenCalledWith(4);
    await fireEvent.click(screen.getByText("Or look through the docs yourself"));
    expect(h.onBrowseDocs).toHaveBeenCalledTimes(1);
  });

  it("no related link without a related post", () => {
    show();
    expect(screen.queryByText(/related question/)).toBeNull();
  });
});
