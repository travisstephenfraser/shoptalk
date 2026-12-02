// The worker's session: job context, input mode and history live in this tab's memory; only the
// employee is kept on the device (localStorage, every access guarded).

import type { InputMode, SavedQuestion } from "./operation";
import type { AskResponse, BoardPointer, Employee } from "./types";

export const EMPLOYEE_KEY = "shoptalk.employee";
const ALL_VEHICLES = "all vehicles";

export interface HistoryEntry {
  id: number;
  at: number;
  /** The text and the saved request scope it was asked in. */
  question: SavedQuestion;
  response: AskResponse;
  /** The cited source's vehicle, which can differ from the request scope ("all vehicles"). */
  sourceVehicle: string | null;
  /** The board post made from this answer, so it is never posted twice. */
  posted: BoardPointer | null;
}

export interface SessionState {
  vehicle: string | null;
  /** A document id: the job of the last answered question, or "Ask about this". */
  job: string | null;
  /** The job document's vehicle, to tell whether a vehicle change leaves it valid. */
  jobVehicle: string | null;
  mode: InputMode;
  history: HistoryEntry[];
  employee: Employee | null;
  /** By Ask request id: the board post made from that answer. */
  posted: Record<string, BoardPointer>;
}

/** A job fits a vehicle when its document is for that vehicle or for every vehicle. */
export function jobFits(jobVehicle: string | null, vehicle: string | null): boolean {
  if (jobVehicle !== null && jobVehicle.toLowerCase() === ALL_VEHICLES) return true;
  return vehicle !== null && jobVehicle === vehicle;
}

function readEmployee(storage: Storage | null): Employee | null {
  try {
    const raw = storage?.getItem(EMPLOYEE_KEY);
    if (!raw) return null;
    const e = JSON.parse(raw);
    const ok =
      e && typeof e.id === "string" && typeof e.name === "string" && typeof e.bay === "string" &&
      (e.role === "technician" || e.role === "lead");
    return ok ? { id: e.id, name: e.name, role: e.role, bay: e.bay } : null;
  } catch {
    return null;
  }
}

function defaultStorage(): Storage | null {
  try {
    return globalThis.localStorage ?? null;
  } catch {
    return null;
  }
}

export function createSession(storage: Storage | null = defaultStorage()) {
  let state: SessionState = {
    vehicle: null, job: null, jobVehicle: null, mode: "voice", history: [], employee: readEmployee(storage), posted: {},
  };
  let nextId = 1;
  const listeners = new Set<(s: SessionState) => void>();
  const set = (patch: Partial<SessionState>) => {
    state = { ...state, ...patch };
    for (const l of listeners) l(state);
  };

  return {
    get: () => state,
    subscribe(run: (s: SessionState) => void) {
      listeners.add(run);
      run(state);
      return () => void listeners.delete(run);
    },
    /** Changing or clearing the vehicle clears a job that no longer fits it. */
    setVehicle(vehicle: string | null) {
      const keep = state.job !== null && jobFits(state.jobVehicle, vehicle);
      set({ vehicle, ...(keep ? {} : { job: null, jobVehicle: null }) });
    },
    /** Sets the job when its document fits the current vehicle; otherwise leaves it unset. */
    setJob(doc: string, docVehicle: string) {
      if (jobFits(docVehicle, state.vehicle)) set({ job: doc, jobVehicle: docVehicle });
      else set({ job: null, jobVehicle: null });
    },
    clearJob() {
      set({ job: null, jobVehicle: null });
    },
    setMode(mode: InputMode) {
      if (mode !== state.mode) set({ mode });
    },
    addHistory(question: SavedQuestion, response: AskResponse) {
      const entry: HistoryEntry = {
        id: nextId++,
        at: Date.now(),
        question,
        response,
        sourceVehicle: response.sources?.[0]?.vehicle ?? null,
        posted: state.posted[response.request_id] ?? null,
      };
      set({ history: [entry, ...state.history] });
    },
    /** A post was made from the answer to Ask request `requestId`. */
    markPosted(requestId: string, pointer: BoardPointer) {
      set({
        posted: { ...state.posted, [requestId]: pointer },
        history: state.history.map((h) => (h.response.request_id === requestId ? { ...h, posted: pointer } : h)),
      });
    },
    /** The post made from that answer was withdrawn (Undo): the answer can be sent again. */
    unmarkPosted(requestId: string) {
      const { [requestId]: _gone, ...rest } = state.posted;
      set({
        posted: rest,
        history: state.history.map((h) => (h.response.request_id === requestId ? { ...h, posted: null } : h)),
      });
    },
    postedFor: (requestId: string): BoardPointer | null => state.posted[requestId] ?? null,
    setEmployee(employee: Employee | null) {
      try {
        if (employee) storage?.setItem(EMPLOYEE_KEY, JSON.stringify(employee));
        else storage?.removeItem(EMPLOYEE_KEY);
      } catch {
        /* storage blocked: keep it for this tab only */
      }
      set({ employee });
    },
  };
}

export type Session = ReturnType<typeof createSession>;
