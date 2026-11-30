<script lang="ts">
  // The app shell. Ask is the home screen and the first thing anyone sees: no setup, no vehicle to
  // pick (ShopTalk matches the question to a document and asks only when the match is ambiguous).
  // Board and Docs are secondary screens opened from Ask's header, each with a single way back to
  // Ask. A name is asked for only when someone posts or opens the board. Ask stays mounted while hidden so its answer and any question
  // in flight survive a trip to the board; an unsent tip is kept here (memory only) while the Board
  // screen is closed.
  import { onDestroy, onMount, tick, untrack } from "svelte";
  import AskScreen from "./ask/AskScreen.svelte";
  import Board from "./board/Board.svelte";
  import DebugDrawer from "./ask/DebugDrawer.svelte";
  import Docs from "./docs/Docs.svelte";
  import { contentWords, type DocsView, type Highlight } from "./docs/docs";
  import { memoryKeeper, readSeen, sameAsAsked, tipVehicle, unseenCount, type BoardView, type Draft, type TipKeeper } from "./board/board";
  import { ApiError } from "./lib/api";
  import type { OperationRecorder, SavedQuestion } from "./lib/operation";
  import type { Session } from "./lib/session";
  import type { AskResponse, Mode, Post } from "./lib/types";
  import { BADGE_POLL_MS, type ShellApi, type Tab } from "./shell";

  function deviceStorage(): Storage | null {
    try {
      return globalThis.localStorage ?? null;
    } catch {
      return null;
    }
  }

  let {
    api,
    recorder,
    session,
    storage = deviceStorage(),
    now,
    clockNow,
    uuid,
    pollMs = BADGE_POLL_MS,
    tipKeeper,
  }: {
    api: ShellApi;
    recorder: OperationRecorder;
    session: Session;
    storage?: Storage | null;
    /** The gesture clock (performance.now) for the mics. */
    now?: () => number;
    /** Wall-clock time, for "4 min" labels. */
    clockNow?: () => number;
    uuid?: () => string;
    pollMs?: number;
    /** Where an unsent tip is kept; tests pass one to watch it. Defaults to this tab's memory. */
    tipKeeper?: TipKeeper;
  } = $props();

  let s = $state(untrack(() => session.get()));
  $effect.pre(() => session.subscribe((v) => (s = v)));
  let tab = $state<Tab>("ask");
  let view = $state<BoardView>({ kind: "feed" });
  let docsView = $state<DocsView>({ kind: "home" });
  let debugOpen = $state(false);
  let wordmark = $state<HTMLButtonElement | undefined>();
  function closeDebug() {
    debugOpen = false;
    void tick().then(() => wordmark?.focus());
  }
  let returnTab: Tab = "ask";
  let vehicles = $state<string[]>([]);
  let myPosts = $state<Post[]>([]);
  let seenTick = $state(0);
  let mode = $state<Mode | null>(null);
  // The unsent tip, kept while its composer is off screen. Not reactive: the composer reads it once
  // when it mounts. Cleared on Cancel, Save and any change of person.
  const keeper: TipKeeper = untrack(() => tipKeeper) ?? memoryKeeper();

  const badge = $derived.by(() => {
    void seenTick;
    return s.employee ? unseenCount(myPosts, readSeen(storage)) : 0;
  });

  async function refreshBadge() {
    const me = session.get().employee;
    if (!me) return;
    try {
      const r = await api.posts({ author_id: me.id });
      if (session.get().employee?.id === me.id) myPosts = r.posts;
    } catch {
      /* keep the last count; the next poll tries again */
    }
  }

  // A person remembered on this device is signed in to the API again (the header is in memory only).
  // Switch person bumps `attempt`, so a lookup still in flight then never commits or signs anyone out.
  let attempt = 0;
  async function resume() {
    const me = session.get().employee;
    if (!me) return;
    const mine = ++attempt;
    const current = () => mine === attempt && session.get().employee?.id === me.id;
    try {
      const emp = await api.signin(me.id);
      if (current()) api.setEmployee(emp.id);
    } catch (e) {
      if (current() && e instanceof ApiError && e.status === 401) {
        api.signout();
        session.setEmployee(null);
      }
    }
  }

  // Re-read my posts whenever the person changes.
  $effect(() => {
    const id = s.employee?.id;
    untrack(() => {
      myPosts = [];
      keeper.set(null); // a tip belongs to the person who started it (Switch person, a 401 sign-out)
      if (id) void refreshBadge();
    });
  });

  let timer: ReturnType<typeof setInterval> | undefined;
  function onVisibility() {
    if (document.visibilityState !== "hidden") void refreshBadge();
  }
  onMount(() => {
    api.vehicles().then((v) => (vehicles = v.vehicles), () => {});
    api.mode().then((m) => (mode = m.mode), () => {});
    void resume();
    timer = setInterval(() => {
      if (document.visibilityState !== "hidden") void refreshBadge();
    }, pollMs);
    document.addEventListener("visibilitychange", onVisibility);
  });
  onDestroy(() => {
    clearInterval(timer);
    clearTimeout(pressTimer);
    document.removeEventListener("visibilitychange", onVisibility);
  });

  function select(t: Tab) {
    if (t === "board" && tab === "board") view = { kind: "feed" };
    if (t === "docs" && tab === "docs") docsView = { kind: "home" };
    tab = t;
  }

  function postToBoard(q: SavedQuestion, r: AskResponse) {
    view = {
      kind: "confirm",
      draft: {
        question: q.text, vehicle: r.vehicle ?? q.context.vehicle, job: r.job ?? q.context.job, from: r.request_id, asked: q.sent ?? q.text,
      },
    };
    returnTab = tab;
    tab = "board";
  }
  // Ask hand-offs into Docs: a source link opens that passage with its citation marked; Browse docs
  // opens search with the missed question's content words, for the vehicle it was asked in.
  function openPassage(chunkId: string, highlight?: Highlight) {
    docsView = { kind: "passage", doc: chunkId.split("#")[0], chunk: chunkId, highlight };
    tab = "docs";
  }
  function browseDocs(q: SavedQuestion) {
    docsView = { kind: "search", q: contentWords(q.text), vehicle: q.context.vehicle };
    tab = "docs";
  }
  // Record a tip: a fresh draft with no Ask origin, scoped by the job's document (no vehicle for an
  // all-vehicles job). Cancel on it returns to the Board feed, wherever it started; Back to job after
  // saving returns to the Docs outline it was started from (`outline`), or to Ask from the feed.
  function startTip(scope: { vehicle: string | null; job: string | null }, outline?: string) {
    keeper.set(null);
    view = { kind: "confirm", draft: { kind: "tip", question: "", vehicle: scope.vehicle, job: scope.job, ...(outline ? { outline } : {}) } };
    tab = "board";
  }
  function tipFromFeed() {
    const st = session.get();
    startTip({ vehicle: tipVehicle(st.job === null ? null : st.jobVehicle, st.vehicle), job: st.job });
  }
  function draftFromDocs(draft: Draft) {
    view = { kind: "confirm", draft };
    returnTab = "docs";
    tab = "board";
  }

  // Long-press the wordmark for 600 ms to open the team's debug drawer.
  const LONG_PRESS_MS = 600;
  let pressTimer: ReturnType<typeof setTimeout> | undefined;
  function pressStart() {
    clearTimeout(pressTimer);
    pressTimer = setTimeout(() => (debugOpen = true), LONG_PRESS_MS);
  }
  function pressEnd() {
    clearTimeout(pressTimer);
  }
  const lastResponse = $derived(s.history[0]?.response ?? null);
  function openBoard(postId: number, tip = false) {
    view = { kind: "thread", id: postId, tip };
    tab = "board";
  }
  function switchPerson() {
    attempt++;
    api.signout();
    session.setEmployee(null); // the employee effect clears an unsent tip
    view = { kind: "feed" }; // nothing of the previous person's draft or thread carries over
    tab = "board"; // the board asks who is there
  }
  /** Cancel on a draft: back to wherever it came from (a tip, to the board). */
  function leaveDraft() {
    const wasTip = view.kind === "confirm" && view.draft.kind === "tip";
    if (wasTip) keeper.set(null);
    view = { kind: "feed" };
    tab = wasTip ? "board" : returnTab;
  }
  /** The one way back from Board and Docs. */
  function home() {
    if (tab === "board" && view.kind === "confirm" && view.draft.kind === "tip") keeper.set(null);
    view = { kind: "feed" };
    docsView = { kind: "home" };
    tab = "ask";
  }
  // The post is the Ask question's own thread only if it is the same question in the same scope;
  // after an edit or a removed tag it is a related thread, and the answer still offers Post to board.
  // Only a returned question is an Ask pointer: a tip never marks an Ask answer as posted.
  function posted(draft: Draft, post: Post) {
    if (draft.kind === "tip" || post.kind === "tip") {
      if (draft.kind === "tip") {
        if (keeper.get()?.draft === draft) keeper.set(null);
        // Saved while the Board tab was closed: show it saved, so the composer can't save it twice.
        if (view.kind === "confirm" && view.draft === draft) view = { kind: "posted", post, outline: draft.outline };
      }
      return;
    }
    if (draft.from && post.kind === "question") {
      session.markPosted(draft.from, { post_id: post.id, severity: post.severity, status: post.status, identical: sameAsAsked(draft, post) });
    }
  }

  const TITLES: Record<Tab, string> = { ask: "Ask", board: "Shop board", docs: "Docs" };
</script>

<div class="app">
  <header class="head">
    {#if tab === "ask"}
      <!-- The debug drawer's opener: long-press with a pointer, or Enter or Space from the keyboard.
           A plain click (a short tap) does nothing, so a tap on the wordmark never opens it. -->
      <button
        type="button"
        class="wordmark"
        bind:this={wordmark}
        aria-haspopup="dialog"
        onpointerdown={pressStart}
        onpointerup={pressEnd}
        onpointerleave={pressEnd}
        onpointercancel={pressEnd}
        onkeydown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            debugOpen = true;
          }
        }}
        oncontextmenu={(e) => e.preventDefault()}>ShopTalk</button>
      <nav class="nav" aria-label="More">
        <button type="button" class="navbtn" onclick={() => select("board")}>
          Board{#if badge > 0}<i class="st-badge" title="New answers on your posts">{badge}</i>{/if}
        </button>
        <button type="button" class="navbtn" onclick={() => select("docs")}>Docs</button>
      </nav>
    {:else}
      {#if tab === "board" && view.kind === "confirm"}
        <!-- A draft has one way out: its own Cancel or Post. Before it, the name step needs one too. -->
        {#if !s.employee}
          <button type="button" class="back" onclick={leaveDraft}>Cancel</button>
        {/if}
        <h1 class="title">{view.draft.kind === "tip" ? "Record a tip" : "Post to board"}</h1>
      {:else if tab === "board" && view.kind === "posted"}
        <!-- Posted carries its own next steps. -->
        <h1 class="title">Shop board</h1>
      {:else}
        <button type="button" class="back" onclick={home}><span aria-hidden="true">←</span> Back to Ask</button>
        <h1 class="title">{TITLES[tab]}</h1>
      {/if}
    {/if}
  </header>

  <div class="screen" hidden={tab !== "ask"}>
    <AskScreen
      {api}
      {recorder}
      {session}
      active={tab === "ask"}
      {now}
      {uuid}
      onPostToBoard={postToBoard}
      onOpenBoard={openBoard}
      onOpenPassage={openPassage}
      onBrowseDocs={browseDocs}
    />
  </div>
  {#if tab === "board"}
    <main class="screen pad">
      {#if s.employee && view.kind === "feed"}
        <p class="me">Signed in as <b>{s.employee.name}</b> <button type="button" class="switch" onclick={switchPerson}>Switch person</button></p>
      {/if}
      <Board
        {api}
        {recorder}
        {session}
        {vehicles}
        {view}
        {storage}
        {now}
        {clockNow}
        {uuid}
        onView={(v) => (view = v)}
        onPosted={posted}
        onLeave={leaveDraft}
        onBackToJob={() => {
          const outline = view.kind === "posted" ? view.outline : undefined;
          view = { kind: "feed" };
          if (outline) {
            docsView = { kind: "outline", doc: outline };
            tab = "docs";
          } else tab = "ask";
        }}
        onSeen={() => seenTick++}
        onRecordTip={tipFromFeed}
        tipKeeper={keeper}
      />
    </main>
  {:else if tab === "docs"}
    <main class="screen pad">
      <Docs
        {api}
        {session}
        view={docsView}
        onView={(v) => (docsView = v)}
        onGoAsk={() => (tab = "ask")}
        onPostToBoard={draftFromDocs}
        onOpenBoard={openBoard}
        onRecordTip={mode === "team" && s.employee ? (scope) => startTip(scope, scope.job) : undefined}
      />
    </main>
  {/if}
  {#if debugOpen}
    <DebugDrawer response={lastResponse} onClose={closeDebug} />
  {/if}
</div>

<style>
  .app { display: flex; flex-direction: column; min-height: 100dvh; max-width: 480px; margin: 0 auto; background: var(--ground); }
  .head { display: flex; justify-content: space-between; align-items: center; gap: var(--space-2); padding: var(--space-4) var(--space-4) var(--space-2); }
  .wordmark { background: none; border: 0; padding: 0; margin: 0; cursor: default; font: 800 15px/1 var(--font-sans); color: var(--ink); user-select: none; -webkit-user-select: none; touch-action: manipulation; }
  .nav { display: flex; gap: var(--space-1); }
  .navbtn { position: relative; min-height: var(--size-touch); padding: 0 var(--space-3); background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius-pill); font: 700 12px/1 var(--font-sans); color: var(--ink-muted); cursor: pointer; }
  .navbtn .st-badge { top: -4px; right: -4px; font-style: normal; }
  .back { display: inline-flex; align-items: center; gap: 6px; min-height: var(--size-touch); padding: 0; background: none; border: 0; font: 700 13px/1 var(--font-sans); color: var(--link); cursor: pointer; }
  .title { margin: 0; font: 700 13px/1 var(--font-sans); color: var(--ink-muted); }
  .me { display: flex; align-items: center; gap: var(--space-2); margin: 0 0 var(--space-2); font: 400 12px/1.3 var(--font-sans); color: var(--ink-muted); }
  .me b { color: var(--ink); font-weight: 600; }
  .switch { background: none; border: 0; padding: 0; min-height: 24px; font: 600 11px/1.2 var(--font-sans); color: var(--link); cursor: pointer; }
  .screen { flex: 1; display: flex; flex-direction: column; }
  .screen[hidden] { display: none; }
  .pad { padding: var(--space-3) var(--space-4) 0; }
</style>
