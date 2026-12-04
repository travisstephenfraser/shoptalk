// Undo for the toast after an action: revert my newest undoable activity entries that this action
// made, newest first, through the same /api/activity/{id}/undo the activity sheet uses.

import type { Api } from "../lib/api";
import type { ActivityEntry } from "../lib/types";

export type UndoApi = Pick<Api, "activity" | "undo">;

/** Undo every undoable entry of mine that `made` picks out, newest first. Returns how many. */
export async function undoWhere(api: UndoApi, made: (e: ActivityEntry) => boolean): Promise<number> {
  const { entries } = await api.activity();
  const targets = entries.filter((e) => e.kind !== "undo" && e.undoable && made(e));
  for (const e of targets) await api.undo(e.id);
  return targets.length;
}
