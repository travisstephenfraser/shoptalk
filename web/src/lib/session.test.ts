import { describe, expect, it, vi } from "vitest";
import { EMPLOYEE_KEY, createSession } from "./session";
import type { AskResponse, Employee } from "./types";

const jordan: Employee = { id: "T-0142", name: "Jordan R.", role: "technician", bay: "Bay 3" };

function memoryStorage(): Storage {
  const m = new Map<string, string>();
  return {
    get length() {
      return m.size;
    },
    clear: () => m.clear(),
    getItem: (k) => m.get(k) ?? null,
    key: (i) => [...m.keys()][i] ?? null,
    removeItem: (k) => void m.delete(k),
    setItem: (k, v) => void m.set(k, String(v)),
  };
}

describe("session", () => {
  it("changing the vehicle clears a job for another vehicle and keeps an all-vehicles job", () => {
    const s = createSession(null);
    s.setVehicle("Tarn sedan");
    s.setJob("front-brake-pads", "Tarn sedan");
    s.setVehicle("Tarn sedan");
    expect(s.get().job).toBe("front-brake-pads");
    s.setVehicle("Larch pickup");
    expect(s.get().job).toBeNull();
    s.setJob("lift-operation", "all vehicles");
    s.setVehicle("Tarn sedan");
    expect(s.get().job).toBe("lift-operation");
  });

  it("clearing the vehicle clears a vehicle-specific job", () => {
    const s = createSession(null);
    s.setVehicle("Tarn sedan");
    s.setJob("front-brake-pads", "Tarn sedan");
    s.setVehicle(null);
    expect(s.get()).toMatchObject({ vehicle: null, job: null });
  });

  it("refuses a job that does not fit the current vehicle", () => {
    const s = createSession(null);
    s.setVehicle("Larch pickup");
    s.setJob("front-brake-pads", "Tarn sedan");
    expect(s.get().job).toBeNull();
  });

  it("remembers the input mode and history for the session only, newest first", () => {
    const s = createSession(null);
    expect(s.get().mode).toBe("voice");
    s.setMode("type");
    const r = { verdict: "PASS" } as AskResponse;
    s.addHistory({ text: "a", context: { vehicle: null, job: null, mode: "type" } }, r);
    s.addHistory({ text: "b", context: { vehicle: "Tarn sedan", job: null, mode: "voice" } }, r);
    expect(s.get().history.map((h) => h.question.text)).toEqual(["b", "a"]);
    expect(s.get().mode).toBe("type");
  });

  it("history keeps the request scope and the cited source's vehicle", () => {
    const s = createSession(null);
    const r = { verdict: "QUOTED", sources: [{ vehicle: "all vehicles" }] } as unknown as AskResponse;
    s.addHistory({ text: "jack", context: { vehicle: "Tarn sedan", job: null, mode: "voice" } }, r);
    expect(s.get().history[0]).toMatchObject({ question: { context: { vehicle: "Tarn sedan" } }, sourceVehicle: "all vehicles" });
  });

  it("keeps the employee in localStorage and survives storage that throws", () => {
    const store = memoryStorage();
    const a = createSession(store);
    a.setEmployee(jordan);
    expect(JSON.parse(store.getItem(EMPLOYEE_KEY)!)).toEqual(jordan);
    expect(createSession(store).get().employee).toEqual(jordan);
    a.setEmployee(null);
    expect(store.getItem(EMPLOYEE_KEY)).toBeNull();

    store.setItem(EMPLOYEE_KEY, "{not json");
    expect(createSession(store).get().employee).toBeNull();
    store.setItem(EMPLOYEE_KEY, JSON.stringify({ id: 3 }));
    expect(createSession(store).get().employee).toBeNull();

    const broken = { getItem: vi.fn(() => { throw new Error("blocked"); }), setItem: vi.fn(() => { throw new Error("blocked"); }), removeItem: vi.fn(() => { throw new Error("blocked"); }) } as unknown as Storage;
    const b = createSession(broken);
    expect(b.get().employee).toBeNull();
    expect(() => b.setEmployee(jordan)).not.toThrow();
    expect(b.get().employee).toEqual(jordan);
  });

  it("a post made from an answer is remembered on that answer and its history entry", () => {
    const s = createSession(null);
    const r1 = { request_id: "r1", sources: [] } as unknown as AskResponse;
    const r2 = { request_id: "r2", sources: [] } as unknown as AskResponse;
    const q = { text: "q", context: { vehicle: null, job: null, mode: "type" as const } };
    s.addHistory(q, r1);
    s.addHistory(q, r2);
    expect(s.postedFor("r1")).toBeNull();
    s.markPosted("r1", { post_id: 9, severity: "low", status: "open", identical: true });
    expect(s.postedFor("r1")).toEqual({ post_id: 9, severity: "low", status: "open", identical: true });
    expect(s.get().history.map((h) => h.posted?.post_id ?? null)).toEqual([null, 9]);
    s.unmarkPosted("r1"); // the post was withdrawn with Undo
    expect(s.postedFor("r1")).toBeNull();
    expect(s.get().history.map((h) => h.posted)).toEqual([null, null]);
  });

  it("notifies subscribers", () => {
    const s = createSession(null);
    const seen: (string | null)[] = [];
    const off = s.subscribe((v) => seen.push(v.vehicle));
    s.setVehicle("Tarn sedan");
    off();
    s.setVehicle(null);
    expect(seen).toEqual([null, "Tarn sedan"]);
  });
});
