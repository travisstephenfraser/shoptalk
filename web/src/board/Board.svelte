<script lang="ts">
  // The Board tab: sign-in first (role-play), then the requested view. The shell owns which view is
  // shown so Ask can open Confirm or a thread directly.
  import { onMount } from "svelte";
  import { untrack } from "svelte";
  import type { OperationRecorder } from "../lib/operation";
  import type { Session } from "../lib/session";
  import type { DocSummary, Employee, Mode, Post, ScriptLine } from "../lib/types";
  import type { BoardApi } from "../shell";
  import TooLoud from "../ask/TooLoud.svelte";
  import BoardFeed from "./BoardFeed.svelte";
  import ConfirmPost from "./ConfirmPost.svelte";
  import Posted from "./Posted.svelte";
  import SignIn from "./SignIn.svelte";
  import ThreadView from "./ThreadView.svelte";
  import type { BoardView, Draft, TipKeeper } from "./board";

  let {
    api,
    recorder,
    session,
    vehicles,
    view,
    storage,
    now,
    clockNow,
    uuid,
    onView,
    onPosted,
    onLeave,
    onBackToJob,
    onSeen,
    onRecordTip,
    tipKeeper,
  }: {
    api: BoardApi;
    recorder: OperationRecorder;
    session: Session;
    vehicles: string[];
    view: BoardView;
    storage: Storage | null;
    now?: () => number;
    clockNow?: () => number;
    uuid?: () => string;
    onView: (v: BoardView) => void;
    /** A post was made from `draft` (the draft as Confirm got it), even if Confirm has since gone. */
    onPosted?: (draft: Draft, post: Post) => void;
    /** Cancel on Confirm: back to wherever the draft came from. */
    onLeave: () => void;
    onBackToJob: () => void;
    onSeen: () => void;
    /** Record a tip from the feed (team mode only; the shell picks the scope). */
    onRecordTip?: () => void;
    /** Where an unsent tip waits while the Board tab is closed. */
    tipKeeper?: TipKeeper;
  } = $props();

  let s = $state(untrack(() => session.get()));
  $effect.pre(() => session.subscribe((v) => (s = v)));
  let pilot = $state<Mode | null>(null);
  let questions = $state<ScriptLine[]>([]);
  let replies = $state<ScriptLine[]>([]);
  let docs = $state<DocSummary[]>([]);
  let loadFailed = $state(false);

  const systems = $derived([...new Set(docs.map((d) => d.system))]);

  async function load() {
    loadFailed = false;
    try {
      const m = (await api.mode()).mode;
      if (m === "session") {
        const sc = await api.script();
        questions = sc.board_questions;
        replies = sc.board_replies;
      }
      pilot = m;
    } catch {
      loadFailed = true;
      return;
    }
    api.docs().then((d) => (docs = d.documents), () => {});
  }
  onMount(() => void load());

  // A write refused as "unknown employee": the person it was sent as is no longer valid. Only that
  // person is signed out; someone who signed in since (Switch person) stays.
  function signedOut(who: Employee) {
    if (session.get().employee?.id !== who.id) return;
    api.signout();
    session.setEmployee(null);
  }
  const clock = () => (clockNow ? clockNow() : Date.now());
</script>

<div class="board">
  {#if loadFailed}
    <TooLoud tone="outage" title="Couldn't reach ShopTalk on this computer." body="Check that it's running, then try again." onRetry={load} />
  {:else if !s.employee}
    <SignIn {api} title={view.kind === "confirm" ? "Who's posting this?" : "Who are you?"} onSignedIn={(e) => session.setEmployee(e)} />
  {:else if view.kind === "confirm"}
    {@const outline = view.draft.outline}
    {#key view.draft}
      <ConfirmPost
        {api}
        {recorder}
        employee={s.employee}
        draft={view.draft}
        {docs}
        {pilot}
        lines={questions}
        {uuid}
        {now}
        onCancel={onLeave}
        onCommitted={(post, draft) => onPosted?.(draft, post)}
        onPosted={(post) => onView({ kind: "posted", post, outline })}
        onSignedOut={signedOut}
        keeper={tipKeeper}
      />
    {/key}
  {:else if view.kind === "posted"}
    {@const post = view.post}
    <Posted {post} onViewBoard={() => onView({ kind: "feed" })} onViewTip={() => onView({ kind: "thread", id: post.id, tip: post.kind === "tip" })} {onBackToJob} backToDocs={!!view.outline} />
  {:else if view.kind === "thread"}
    {#key view.id}
      <ThreadView
        {api}
        {recorder}
        employee={s.employee}
        postId={view.id}
        tip={view.tip ?? false}
        {docs}
        {pilot}
        lines={replies}
        {storage}
        {now}
        {clockNow}
        {uuid}
        onBack={() => onView({ kind: "feed" })}
        {onSeen}
        onSignedOut={signedOut}
      />
    {/key}
  {:else}
    <BoardFeed
      {api}
      employee={s.employee}
      {vehicles}
      {systems}
      now={clock}
      onOpen={(id, tip) => onView({ kind: "thread", id, tip })}
      onRecordTip={pilot === "team" ? onRecordTip : undefined}
    />
  {/if}
</div>

<style>
  .board { display: flex; flex-direction: column; gap: var(--space-3); }
</style>
