// Pure rules behind AnswerView and Chooser, kept out of the components so they read in one place.

import type { AskContext, Outcome, SavedQuestion } from "../lib/operation";
import type { BoardPointer, Candidate, Source } from "../lib/types";

export type AnswerState =
  | "error" | "chooser" | "none_board" | "none" | "fail" | "quoted_hazard" | "quoted_steps" | "pass";

export type Shown = Extract<Outcome, { kind: "answer" } | { kind: "failed" }>;

/** Precedence: ERROR/cancelled, candidates, NONE with a board pointer, plain NONE, then the
 * passage states (FAIL, QUOTED), then PASS/RERUN_PASS, which render alike. */
export function answerState(o: Shown): AnswerState {
  if (o.kind === "failed") return "error";
  const r = o.response;
  if (r.verdict === "ERROR" || r.cancelled) return "error";
  if (r.candidates.length > 0) return "chooser";
  if (r.verdict === "NONE") return r.board ? "none_board" : "none";
  if (r.verdict === "FAIL") return "fail";
  if (r.verdict === "QUOTED") {
    return r.type === "hazard" || r.sources.some((s) => s.type === "hazard") ? "quoted_hazard" : "quoted_steps";
  }
  return "pass";
}

/** The value an answer leads with ("79 ft-lb. ..."), or null when it does not lead with a number
 * and a unit. The digits and unit are kept exactly as written. */
export function heroValue(answer: string): { number: string; unit: string } | null {
  const m = /^\s*(\d+(?:[.,]\d+)*(?:\s?(?:-|–|to)\s?\d+(?:[.,]\d+)*)?)\s?([A-Za-z°%µ][A-Za-z0-9°%µ·/-]*)/.exec(answer);
  return m ? { number: m[1], unit: m[2] } : null;
}

/** The document title from a source's header line ("Tarn sedan | Front brake pad replacement | 5. ..."). */
export function documentTitle(s: Source): string {
  const parts = s.text.split("\n", 1)[0].split(" | ");
  return parts.length >= 3 && parts[1].trim() ? parts[1].trim() : s.document;
}
export const sourcePath = (s: Source) => `${documentTitle(s)} › ${s.section}`;

export const BOARD_LINES: Record<BoardPointer["status"], string> = {
  open: "On the board · no answer yet",
  answered: "On the board · answered, not approved",
  approved: "On the board · a lead approved an answer",
};

const isAll = (vehicle: string) => vehicle.toLowerCase() === "all vehicles";

export interface Tile {
  candidate: Candidate;
  /** The re-ask this tile sends, or null when it opens the passage instead. */
  reask: SavedQuestion | null;
}

/** One tile per candidate. A tile re-asks only when choosing its vehicle leaves a single scope (no
 * other candidate for that vehicle, and no all-vehicles candidate, which fits every vehicle) and that
 * vehicle is not already the request's, so an ambiguous request is never repeated unchanged. */
export function chooserPlan(candidates: Candidate[], question: SavedQuestion) {
  const vehicles = candidates.map((c) => c.vehicle);
  const vehicleOnly = candidates.length > 1 && !vehicles.some(isAll) && new Set(vehicles).size === vehicles.length;
  const tiles: Tile[] = candidates.map((c) => {
    const scopes = candidates.filter((o) => o.vehicle === c.vehicle || isAll(o.vehicle)).length;
    const single = !isAll(c.vehicle) && scopes === 1 && c.vehicle !== question.context.vehicle;
    const context: AskContext = { vehicle: c.vehicle, job: null, mode: question.context.mode };
    return { candidate: c, reask: single ? { text: question.text, context } : null };
  });
  return {
    heading: vehicleOnly ? "Which vehicle are you on?" : "Which one are you working on?",
    tiles,
    needsNaming: tiles.some((t) => t.reask === null),
  };
}
