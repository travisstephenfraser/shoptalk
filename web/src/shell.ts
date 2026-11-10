// The app shell's API surface: everything Ask, the board and Docs call.

import type { Api } from "./lib/api";

export type AskApi = Pick<Api, "mode" | "vehicles" | "vocabulary" | "script" | "ask" | "transcribe" | "cancel">;
export type BoardApi = Pick<
  Api,
  | "mode" | "script" | "docs" | "roster" | "signin" | "setEmployee" | "signout" | "createPost" | "createTip" | "posts" | "post" | "answer" | "vote" | "approve"
  | "addNote" | "removeNote" | "transcribe" | "cancel"
>;
export type DocsApi = Pick<Api, "docs" | "doc" | "search" | "posts" | "contacts">;
export type ShellApi = AskApi & BoardApi & DocsApi;

export type Tab = "ask" | "board" | "docs";

/** How often the Board badge re-reads my posts while the page is visible. */
export const BADGE_POLL_MS = 30_000;
