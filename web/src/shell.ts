// The app shell's API surface: everything Ask, the board and Docs call.

import type { Api } from "./lib/api";

export type AskApi = Pick<Api, "mode" | "vehicles" | "vocabulary" | "script" | "ask" | "transcribe" | "cancel" | "post">;
export type BoardApi = Pick<
  Api,
  | "mode" | "script" | "docs" | "roster" | "signin" | "setEmployee" | "signout" | "createPost" | "createTip" | "posts" | "post" | "answer" | "vote" | "approve"
  | "addNote" | "removeNote" | "transcribe" | "cancel"
>;
export type DocsApi = Pick<Api, "docs" | "doc" | "search" | "posts" | "contacts">;
/** The new shell also rejects, undoes, and reads and restores Docs history. */
export type ShellApi = AskApi & BoardApi & DocsApi & Pick<Api, "reject" | "activity" | "undo" | "docHistory" | "restore">;

export type Tab = "ask" | "board" | "docs";  // the old shell's tabs, kept for the Board and Docs screens

/** How often the Board badge re-reads my posts while the page is visible. */
export const BADGE_POLL_MS = 30_000;
