// The app shell's API surface: everything Ask and the board call. Docs (Task 13) adds its routes.

import type { Api } from "./lib/api";

export type AskApi = Pick<Api, "mode" | "vehicles" | "vocabulary" | "script" | "ask" | "transcribe" | "cancel">;
export type BoardApi = Pick<
  Api,
  | "mode" | "script" | "docs" | "roster" | "signin" | "signout" | "createPost" | "posts" | "post" | "answer" | "vote" | "approve"
  | "addNote" | "removeNote" | "transcribe" | "cancel"
>;
export type ShellApi = AskApi & BoardApi;

export type Tab = "ask" | "board" | "docs";

/** How often the Board badge re-reads my posts while the page is visible. */
export const BADGE_POLL_MS = 30_000;
