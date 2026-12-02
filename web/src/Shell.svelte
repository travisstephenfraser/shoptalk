<script lang="ts">
  // The app shell, after the Ask / Answer / Approve prototype (docs/prototypes/shoptalk-v2.html).
  // Everyone can Ask and Answer; a lead also gets Approve. The header carries Docs and the person's
  // avatar (their activity, with Undo). Everything else opens as a sheet over the screen, and every
  // change shows a toast with Undo for a few seconds. Ask stays mounted while hidden, so a question
  // in flight survives a trip to another tab.
  import { onDestroy, onMount, tick, untrack } from "svelte";
  import AskScreen from "./ask/AskScreen.svelte";
  import DebugDrawer from "./ask/DebugDrawer.svelte";
  import SignIn from "./board/SignIn.svelte";
  import { markSeen, noteTargets, readSeen } from "./board/board";
  import { contentWords } from "./docs/docs";
  import ActivitySheet from "./app/ActivitySheet.svelte";
  import AnswerTab from "./app/AnswerTab.svelte";
  import ApproveTab from "./app/ApproveTab.svelte";
  import ComposeSheet from "./app/ComposeSheet.svelte";
  import DocSheet from "./app/DocSheet.svelte";
  import DocsSheet from "./app/DocsSheet.svelte";
  import EditSheet from "./app/EditSheet.svelte";
  import HistorySheet from "./app/HistorySheet.svelte";
  import LaterSheet from "./app/LaterSheet.svelte";
  import NotePicker from "./app/NotePicker.svelte";
  import Sheet from "./app/Sheet.svelte";
  import TipSheet from "./app/TipSheet.svelte";
  import TrackerSheet from "./app/TrackerSheet.svelte";
  import { approveQueue, initials, rankTargets, readStash, writeStash, type DocsUi } from "./app/flow";
  import { ICON } from "./app/icons";
  import { undoWhere } from "./app/undo";
  import { ApiError } from "./lib/api";
  import type { OperationRecorder, SavedQuestion } from "./lib/operation";
  import type { Session } from "./lib/session";
  import type { Answer, AskResponse, DocSummary, Employee, Mode, Post } from "./lib/types";
  import { BADGE_POLL_MS, type ShellApi } from "./shell";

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
  }: {
    api: ShellApi;
    recorder: OperationRecorder;
    session: Session;
    storage?: Storage | null;
    /** The gesture clock (performance.now) for the mics. */
    now?: () => number;
    /** Wall-clock time, for day labels. */
    clockNow?: () => number;
    uuid?: () => string;
    pollMs?: number;
  } = $props();

  type Tab = "ask" | "answer" | "approve";
  type SheetState =
    | { kind: "signin"; then?: () => void }
    | { kind: "profile" }
    | { kind: "track"; postId: number; from: "profile" | null }
    | { kind: "compose"; post: Post }
    | { kind: "edit"; post: Post; answer: Answer }
    | { kind: "pick"; post: Post; answer: Answer; targets: DocSummary[]; suggested: DocSummary | null; edited: boolean }
    | { kind: "tip" }
    | { kind: "later" }
    | { kind: "docs" }
    | { kind: "doc"; doc: string; chunk: string | null; from: "docs" | "ask" }
    | { kind: "history"; doc: string; from: "docs" | "ask" };

  let s = $state(untrack(() => session.get()));
  $effect.pre(() => session.subscribe((v) => (s = v)));
  const me = $derived(s.employee);
  const lead = $derived(me?.role === "lead");

  let tab = $state<Tab>("ask");
  let sheet = $state<SheetState | null>(null);
  let posts = $state<Post[]>([]);
  let docs = $state<DocSummary[]>([]);
  let mode = $state<Mode | null>(null);
  let stash = $state<number[]>([]);
  let focus = $state<number | null>(null);
  let sending = $state<string | null>(null);
  let busy = $state(false);
  let helped = $state<number | null>(null);
  let seenTick = $state(0);
  let historyKey = $state(0);
  let docsUi = $state<DocsUi>({ q: "", vehicle: "All", system: "All", sort: "az" });
  let debugOpen = $state(false);
  let wordmark = $state<HTMLButtonElement | undefined>();

  const myPosts = $derived(me ? posts.filter((p) => p.author.id === me.id) : []);
  const openCount = $derived(posts.filter((p) => p.kind === "question" && p.status === "open" && p.author.id !== me?.id).length);
  const queueCount = $derived(lead ? approveQueue(posts, new Set(stash), null).length : 0);
  const titles = $derived(Object.fromEntries(docs.map((d) => [d.doc, d.title])));
  const uid = () => (uuid ? uuid() : crypto.randomUUID());

  // --- toast with Undo ---------------------------------------------------------------------
  let toast = $state<{ text: string; undo?: () => Promise<void> } | null>(null);
  let toastTimer: ReturnType<typeof setTimeout> | undefined;
  function say(text: string, undo?: () => Promise<void>) {
    clearTimeout(toastTimer);
    toast = { text, undo };
    toastTimer = setTimeout(() => (toast = null), undo ? 5000 : 2600);
  }
  async function runUndo() {
    const undo = toast?.undo;
    clearTimeout(toastTimer);
    toast = null;
    if (!undo) return;
    try {
      await undo();
      say("Undone.");
    } catch {
      say("Couldn't undo that. Someone may have built on it.");
    }
    await refresh();
  }
  /** Undo for a board change: revert my newest matching activity entries. */
  const undoing = (made: Parameters<typeof undoWhere>[1]) => async () => {
    if ((await undoWhere(api, made)) === 0) throw new Error("nothing to undo");
  };

  // --- data --------------------------------------------------------------------------------
  async function refresh() {
    try {
      posts = (await api.posts()).posts;
    } catch {
      /* keep the last list; the next poll tries again */
    }
  }
  async function loadHelped() {
    if (!session.get().employee) return (helped = null);
    try {
      const week = Date.now() - 7 * 86_400_000;
      helped = (await api.activity()).entries.filter((e) => e.kind === "answer" && !e.undone && Date.parse(e.created_at) >= week).length;
    } catch {
      helped = null;
    }
  }
  const isNew = (p: Post) => {
    void seenTick;
    return !!p.latest_reply_at && readSeen(storage)[String(p.id)] !== p.latest_reply_at;
  };

  // A person remembered on this device is signed in to the API again (the header is in memory only).
  // Switch person bumps `attempt`, so a lookup still in flight then never commits or signs anyone out.
  let attempt = 0;
  async function resume() {
    const who = session.get().employee;
    if (!who) return;
    const mine = ++attempt;
    const current = () => mine === attempt && session.get().employee?.id === who.id;
    try {
      const emp = await api.signin(who.id);
      if (current()) api.setEmployee(emp.id);
    } catch (e) {
      if (current() && e instanceof ApiError && e.status === 401) {
        api.signout();
        session.setEmployee(null);
      }
    }
  }

  // A new person: their own stash, and no Approve tab unless they lead.
  $effect(() => {
    const id = me?.id ?? null;
    const isLead = lead;
    untrack(() => {
      stash = id ? readStash(storage, id) : [];
      focus = null;
      helped = null;
      if (!isLead && tab === "approve") tab = "ask";
    });
  });

  let timer: ReturnType<typeof setInterval> | undefined;
  function onVisibility() {
    if (document.visibilityState !== "hidden") void refresh();
  }
  onMount(() => {
    api.docs().then((d) => (docs = d.documents), () => {});
    api.mode().then((m) => (mode = m.mode), () => {});
    void resume();
    void refresh();
    timer = setInterval(() => {
      if (document.visibilityState !== "hidden") void refresh();
    }, pollMs);
    document.addEventListener("visibilitychange", onVisibility);
  });
  onDestroy(() => {
    clearInterval(timer);
    clearTimeout(toastTimer);
    clearTimeout(pressTimer);
    document.removeEventListener("visibilitychange", onVisibility);
  });

  // --- navigation --------------------------------------------------------------------------
  function select(t: Tab) {
    tab = t;
    sheet = null;
    void refresh();
    if (t === "answer") void loadHelped();
  }
  /** Run `then` as a signed-in person, asking who they are first if nobody is. */
  function asPerson(then: () => void) {
    if (session.get().employee) then();
    else sheet = { kind: "signin", then };
  }
  /** A toast's Undo acts as the person who made the change, so it never outlives them. */
  function clearToast() {
    clearTimeout(toastTimer);
    toast = null;
  }
  function signedIn(e: Employee) {
    const next = sheet?.kind === "signin" ? sheet.then : undefined;
    if (session.get().employee?.id !== e.id) clearToast();
    session.setEmployee(e);
    sheet = null;
    next?.();
  }
  function switchPerson() {
    attempt++;
    clearToast();
    api.signout();
    session.setEmployee(null);
    sheet = { kind: "signin" };
  }
  function track(postId: number, from: "profile" | null = null) {
    const p = posts.find((x) => x.id === postId);
    if (p) {
      markSeen(storage, p.id, p.latest_reply_at);
      seenTick++;
    }
    sheet = { kind: "track", postId, from };
  }
  function openPassage(chunkId: string) {
    sheet = { kind: "doc", doc: chunkId.split("#")[0], chunk: chunkId, from: "ask" };
  }
  function browseDocs(q: SavedQuestion) {
    docsUi = { ...docsUi, q: contentWords(q.text) };
    sheet = { kind: "docs" };
  }

  // --- Ask: send a question the documents don't cover ----------------------------------------
  function send(q: SavedQuestion, r: AskResponse, text: string) {
    asPerson(async () => {
      sending = r.request_id;
      try {
        const post = await api.createPost({
          question: text,
          vehicle: r.vehicle ?? q.context.vehicle,
          job: r.job ?? q.context.job,
          system: null,
          idempotency_key: uid(),
        });
        session.markPosted(r.request_id, { post_id: post.id, severity: post.severity, status: post.status, identical: text === q.text });
        await refresh();
        say("Sent to the shop.", async () => {
          await undoing((e) => e.kind === "question" && e.post_id === post.id)();
          session.unmarkPosted(r.request_id);
        });
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) {
          api.signout();
          session.setEmployee(null);
          sheet = { kind: "signin" };
        } else say(e instanceof ApiError && e.detail === "not_in_script" ? "Only a scripted question can be sent in this session." : "Couldn't send it. Try again.");
      } finally {
        sending = null;
      }
    });
  }

  // --- Answer --------------------------------------------------------------------------------
  function compose(post: Post) {
    asPerson(() => (sheet = { kind: "compose", post }));
  }
  async function answered(post: Post, a: Answer) {
    sheet = null;
    await refresh();
    void loadHelped();
    say(`Answer sent. ${post.author.name} sees it now.`, undoing((e) => e.kind === "answer" && e.answer_id === a.id));
  }

  // --- Approve -------------------------------------------------------------------------------
  const scopeFor = (d: DocSummary) => ({ target_doc: d.doc, confirmed_scope: { vehicle: d.vehicle, system: d.system, job: d.doc } });
  const approvalUndo = (a: Answer) => undoing((e) => e.answer_id === a.id && (e.kind === "approve" || e.kind === "note_added"));
  async function file(post: Post, a: Answer, d: DocSummary, edited: boolean) {
    try {
      await api.addNote(a.id, scopeFor(d));
      say(`${edited ? "Approved with your edit" : "Approved"}. It's in Docs under ${d.title}.`, approvalUndo(a));
    } catch {
      say("Approved, but it couldn't be added to Docs.", approvalUndo(a));
    }
  }
  async function approve(post: Post, a: Answer, text?: string): Promise<boolean> {
    try {
      await api.approve(a.id, text);
    } catch {
      say("Couldn't approve that. It may have changed.");
      await refresh();
      return false;
    }
    if (stash.includes(post.id)) setStash(stash.filter((x) => x !== post.id));
    if (focus === post.id) focus = null;
    const targets = noteTargets(post, docs);
    if (targets.length === 1) await file(post, a, targets[0], text !== undefined);
    else if (targets.length > 1) {
      const ranked = rankTargets(targets, await searchFor(post, text ?? a.text));
      sheet = { kind: "pick", post, answer: a, targets: ranked.targets, suggested: ranked.suggested, edited: text !== undefined };
    }
    else say(text !== undefined ? "Approved with your edit." : "Approved.", approvalUndo(a));
    await refresh();
    return true;
  }
  /** The shop's own document search (local, no model) on the question and its answer, to suggest
   * where the note goes. Null when there is nothing to search or the search fails. */
  async function searchFor(post: Post, answer: string) {
    const words = contentWords(`${post.question} ${answer}`).split(" ").slice(0, 40).join(" ");
    if (!words) return null;
    try {
      return await api.search(words, post.vehicle ?? undefined);
    } catch {
      return null;
    }
  }

  // --- Answer: share a tip before anyone asks ------------------------------------------------
  function shareTip() {
    asPerson(() => (sheet = { kind: "tip" }));
  }
  async function tipSaved(post: Post) {
    sheet = null;
    await refresh();
    say("Tip saved. A lead checks it before it goes in Docs.", undoing((e) => e.kind === "tip" && e.post_id === post.id));
  }

  async function reject(post: Post, a: Answer): Promise<boolean> {
    try {
      await api.reject(a.id);
    } catch {
      say("Couldn't reject that. It may have changed.");
      await refresh();
      return false;
    }
    if (focus === post.id) focus = null;
    say(post.kind === "tip" ? "Tip rejected." : "Rejected. It's open for a better answer.", undoing((e) => e.kind === "reject" && e.answer_id === a.id));
    await refresh();
    return true;
  }
  function setStash(ids: number[]) {
    stash = ids;
    if (me) writeStash(storage, me.id, ids);
  }
  function stashPost(post: Post) {
    setStash([...stash.filter((x) => x !== post.id), post.id]);
    if (focus === post.id) focus = null;
    say("Saved for later.", async () => setStash(stash.filter((x) => x !== post.id)));
  }

  // --- header: long-press the wordmark for the team's debug drawer -------------------------------
  const LONG_PRESS_MS = 600;
  let pressTimer: ReturnType<typeof setTimeout> | undefined;
  function pressStart() {
    clearTimeout(pressTimer);
    pressTimer = setTimeout(() => (debugOpen = true), LONG_PRESS_MS);
  }
  function pressEnd() {
    clearTimeout(pressTimer);
  }
  function closeDebug() {
    debugOpen = false;
    void tick().then(() => wordmark?.focus());
  }
  const lastResponse = $derived(s.history[0]?.response ?? null);
</script>

<div class="app">
  <header class="head" inert={sheet !== null}>
    <!-- The debug drawer's opener: long-press with a pointer, or Enter or Space from the keyboard. -->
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
    <div class="right">
      <button type="button" class="pill" onclick={() => (sheet = { kind: "docs" })}>Docs</button>
      {#if me}
        <button type="button" class="avatar" class:lead aria-label="{me.name}, your activity" onclick={() => (sheet = { kind: "profile" })}>{initials(me.name)}</button>
      {:else}
        <button type="button" class="pill" onclick={() => (sheet = { kind: "signin" })}>Sign in</button>
      {/if}
    </div>
  </header>

  <div class="screen" hidden={tab !== "ask"} inert={sheet !== null}>
    <AskScreen
      {api}
      {recorder}
      {session}
      active={tab === "ask" && sheet === null}
      {now}
      {uuid}
      {myPosts}
      meId={me?.id ?? null}
      {sending}
      {isNew}
      onSend={send}
      onTrack={(id) => track(id)}
      onOpenPassage={openPassage}
      onBrowseDocs={browseDocs}
    />
  </div>
  {#if tab === "answer"}
    <main class="screen scroll" inert={sheet !== null}>
      <AnswerTab {posts} meId={me?.id ?? null} {helped} onCompose={compose} onShareTip={mode === "team" ? shareTip : undefined} />
    </main>
  {:else if tab === "approve" && lead}
    <main class="screen" inert={sheet !== null}>
      <ApproveTab
        {api}
        {posts}
        {stash}
        {focus}
        meId={me?.id ?? null}
        canEdit={mode === "team"}
        onApprove={(p, a) => approve(p, a)}
        onReject={reject}
        onStash={stashPost}
        onEdit={(post, answer) => (sheet = { kind: "edit", post, answer })}
        onOpenLater={() => (sheet = { kind: "later" })}
        onUnstashAll={() => setStash([])}
      />
    </main>
  {/if}

  <nav class="tabs" aria-label="Sections" inert={sheet !== null}>
    <button type="button" class="tab" class:on={tab === "ask"} aria-current={tab === "ask" ? "page" : undefined} onclick={() => select("ask")}>{@html ICON.mic}Ask</button>
    <button type="button" class="tab" class:on={tab === "answer"} aria-current={tab === "answer" ? "page" : undefined} onclick={() => select("answer")}>
      {@html ICON.chat}Answer{#if openCount}<span class="count">{openCount}</span>{/if}
    </button>
    {#if lead}
      <button type="button" class="tab" class:on={tab === "approve"} aria-current={tab === "approve" ? "page" : undefined} onclick={() => select("approve")}>
        {@html ICON.stack}Approve{#if queueCount}<span class="count">{queueCount}</span>{/if}
      </button>
    {/if}
  </nav>

  {#if sheet?.kind === "signin"}
    <Sheet label="Sign in" onBack={() => (sheet = null)}>
      <SignIn {api} title="Who are you?" onSignedIn={signedIn} />
    </Sheet>
  {:else if sheet?.kind === "profile" && me}
    <ActivitySheet
      {api}
      {me}
      {titles}
      {clockNow}
      onSwitch={switchPerson}
      onTrack={(id) => track(id, "profile")}
      onChanged={(msg) => {
        say(msg);
        void refresh();
      }}
      onBack={() => (sheet = null)}
    />
  {:else if sheet?.kind === "track"}
    {@const from = sheet.from}
    <TrackerSheet
      {api}
      postId={sheet.postId}
      meId={me?.id ?? null}
      back={from === "profile" ? "← Your activity" : "← Back"}
      onBack={() => (sheet = from === "profile" ? { kind: "profile" } : null)}
    />
  {:else if sheet?.kind === "compose"}
    {@const post = sheet.post}
    <ComposeSheet {api} {recorder} {post} {mode} {now} {uuid} onDone={(a) => answered(post, a)} onCancel={() => (sheet = null)} />
  {:else if sheet?.kind === "edit"}
    {@const { post, answer } = sheet}
    <EditSheet
      {post}
      {answer}
      {busy}
      onCancel={() => (sheet = null)}
      onSave={async (text) => {
        const [p, a] = [post, answer]; // read before the sheet (and these) go away
        busy = true;
        sheet = null;
        await approve(p, a, text === a.text ? undefined : text);
        busy = false;
      }}
    />
  {:else if sheet?.kind === "pick"}
    {@const { post, answer, targets, suggested, edited } = sheet}
    <NotePicker
      question={post.question}
      {targets}
      {suggested}
      {busy}
      onPick={async (d) => {
        const [p, a, e] = [post, answer, edited]; // read before the sheet (and these) go away
        busy = true;
        sheet = null;
        await file(p, a, d, e);
        busy = false;
      }}
      onSkip={() => {
        const [a, e] = [answer, edited];
        sheet = null;
        say(e ? "Approved with your edit." : "Approved.", approvalUndo(a));
      }}
    />
  {:else if sheet?.kind === "tip"}
    <TipSheet
      {api}
      {recorder}
      {docs}
      vehicle={s.vehicle}
      {now}
      {uuid}
      onSaved={tipSaved}
      onCancel={() => (sheet = null)}
      onSignedOut={() => {
        api.signout();
        session.setEmployee(null);
        sheet = { kind: "signin", then: shareTip };
      }}
    />
  {:else if sheet?.kind === "later"}
    <LaterSheet
      {api}
      items={posts.filter((p) => p.status === "answered" && stash.includes(p.id))}
      onReview={(p) => {
        setStash(stash.filter((x) => x !== p.id));
        focus = p.id;
        sheet = null;
        tab = "approve";
      }}
      onBack={() => (sheet = null)}
    />
  {:else if sheet?.kind === "docs"}
    <DocsSheet {api} {docs} bind:ui={docsUi} {clockNow} onOpen={(doc) => (sheet = { kind: "doc", doc, chunk: null, from: "docs" })} onBack={() => (sheet = null)} />
  {:else if sheet?.kind === "doc"}
    {@const { doc, chunk, from } = sheet}
    {#key doc + (chunk ?? "")}
      <DocSheet
        {api}
        {doc}
        {chunk}
        back={from === "docs" ? "← Docs" : "← Back"}
        onHistory={() => (sheet = { kind: "history", doc, from })}
        onBack={() => (sheet = from === "docs" ? { kind: "docs" } : null)}
      />
    {/key}
  {:else if sheet?.kind === "history"}
    {@const { doc, from } = sheet}
    {#key historyKey}
      <HistorySheet
        {api}
        {doc}
        title={titles[doc] ?? doc}
        {me}
        {clockNow}
        onRestored={() =>
          say("Restored. That added a new version.", async () => {
            await undoing((e) => e.kind === "restore" && e.doc === doc)();
            historyKey++;
          })}
        onBack={() => (sheet = { kind: "doc", doc, chunk: null, from })}
      />
    {/key}
  {/if}

  {#if toast}
    <div class="toast" role="status">
      <span>{toast.text}</span>
      {#if toast.undo}<button type="button" class="undo" onclick={runUndo}>Undo</button>{/if}
    </div>
  {/if}

  {#if debugOpen}
    <DebugDrawer response={lastResponse} onClose={closeDebug} />
  {/if}
</div>

<style>
  .app { position: relative; display: flex; flex-direction: column; height: 100dvh; max-width: 480px; margin: 0 auto; overflow: hidden; background: radial-gradient(circle, rgba(255,255,255,.08) 1px, transparent 1.4px) 0 0 / 16px 16px, var(--ground); }
  .head { display: flex; align-items: center; justify-content: space-between; padding: 22px 20px 12px; flex: none; border-bottom: 1px solid var(--line); background: var(--ground); }
  .wordmark { background: none; border: 0; padding: 0; margin: 0; cursor: default; font: 800 17px/1 var(--font-sans); letter-spacing: -0.01em; color: var(--ink); user-select: none; -webkit-user-select: none; touch-action: manipulation; }
  .right { display: flex; gap: 8px; align-items: center; }
  .pill { height: 36px; padding: 0 14px; border-radius: 999px; border: 1px solid var(--line); background: var(--surface); font: 700 13px/1 var(--font-sans); color: var(--ink-muted); cursor: pointer; }
  .avatar { width: 36px; height: 36px; border-radius: 50%; border: 0; background: var(--surface-raised); color: var(--ink); font: 800 12px/1 var(--font-sans); display: grid; place-items: center; cursor: pointer; }
  .avatar.lead { background: var(--ok-soft); color: var(--ok); }
  .screen { flex: 1; display: flex; flex-direction: column; min-height: 0; }
  .screen[hidden] { display: none; }
  .scroll { overflow-y: auto; }
  .tabs { flex: none; display: flex; padding: 8px 12px 18px; border-top: 1px solid var(--line); background: #161616; }
  .tab { flex: 1; position: relative; display: flex; flex-direction: column; align-items: center; gap: 4px; background: none; border: 0; min-height: 52px; font: 600 11px/1 var(--font-sans); color: var(--ink-faint); cursor: pointer; }
  .tab.on { color: var(--signal); font-weight: 700; }
  .count { position: absolute; top: 0; left: calc(50% + 6px); min-width: 18px; height: 18px; padding: 0 5px; border-radius: 999px; background: var(--ok); color: #0f2216; font: 800 10px/18px var(--font-sans); text-align: center; }
  .toast { position: absolute; left: 16px; right: 16px; bottom: 96px; z-index: 6; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 12px 14px; border-radius: 12px; background: var(--ink); color: var(--ground); font: 600 13px/1.4 var(--font-sans); animation: up .2s ease-out; }
  .undo { flex: none; background: none; border: 0; min-height: 32px; padding: 0 4px; font: 800 13px/1 var(--font-sans); color: var(--ground); text-decoration: underline; text-underline-offset: 3px; cursor: pointer; }
  @keyframes up { from { transform: translateY(24px); opacity: 0; } to { transform: none; opacity: 1; } }
  @media (min-width: 481px) { .app { border-left: 1px solid var(--line); border-right: 1px solid var(--line); } }
  @media (prefers-reduced-motion: reduce) { .toast { animation: none; } }
</style>
