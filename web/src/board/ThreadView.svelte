<script lang="ts">
  // A question page: the question and who asked, the high-severity gate notice, the answers (the
  // lead-approved one first), and a composer whose mic transcribes only. A tip is unrated: it shows
  // Not rated in place of severity and the board-notes line without the caution panel.
  import { onDestroy, onMount } from "svelte";
  import { ApiError, type Api } from "../lib/api";
  import type { OperationRecorder } from "../lib/operation";
  import type { Answer, DocSummary, Employee, Mode, Note, ScriptLine, Thread } from "../lib/types";
  import TooLoud from "../ask/TooLoud.svelte";
  import AnswerCard from "./AnswerCard.svelte";
  import MicButton from "./MicButton.svelte";
  import NoteDialog from "./NoteDialog.svelte";
  import { BUSY, OFF_SCRIPT, SEVERITY, ago, boardVoice, docTitle, hiddenStopsRecording, markSeen, roleName, scriptedLine, severityClass, sortAnswers, voiceNotice } from "./board";

  type ThreadApi = Pick<Api, "post" | "answer" | "vote" | "approve" | "addNote" | "removeNote" | "transcribe" | "cancel">;

  let {
    api,
    recorder,
    employee,
    postId,
    tip = false,
    docs,
    pilot,
    lines,
    storage,
    now,
    clockNow,
    uuid,
    onBack,
    onSeen,
    onSignedOut,
  }: {
    api: ThreadApi;
    recorder: OperationRecorder;
    employee: Employee;
    postId: number;
    /** The opener knew this post is a tip: names it before the thread is read (load-failure copy). */
    tip?: boolean;
    docs: DocSummary[];
    pilot: Mode | null;
    /** Session mode: the catalog's board replies, with their approved variants. */
    lines: readonly ScriptLine[];
    storage: Storage | null;
    /** The gesture clock (performance.now) for the mic. */
    now?: () => number;
    /** Wall-clock time, for "4 min" labels. */
    clockNow?: () => number;
    uuid?: () => string;
    onBack: () => void;
    onSeen?: () => void;
    /** A write was refused as signed out, for `who` (the person it was sent as). */
    onSignedOut?: (who: Employee) => void;
  } = $props();

  let thread = $state<Thread | null>(null);
  let failed = $state(false);
  let draft = $state("");
  let working = $state(false);
  let problem = $state<{ tone: "plain" | "outage"; title: string; body: string } | null>(null);
  let offScript = $state(false);
  let noting = $state<Answer | null>(null);
  /** A write went through but re-reading the thread failed: what's shown may be behind. */
  let stale = $state(false);
  let at = $state(Date.now());
  /** Set on unmount: a write that settles later updates nothing here and calls no UI callback. */
  let destroyed = false;

  const lead = $derived(employee.role === "lead");
  const isTip = $derived(thread ? thread.kind === "tip" : tip);
  const answers = $derived(thread ? sortAnswers(thread.answers) : []);
  const notesFor = (id: number): Note[] => (thread?.notes ?? []).filter((n) => n.answer_id === id);

  const op = boardVoice({
    api: { transcribe: (id, wav) => api.transcribe(id, wav), cancel: (id) => api.cancel(id) },
    recorder: {
      start: (onLimit, onLevel) => recorder.start(onLimit, onLevel),
      stop: () => recorder.stop(),
      discard: () => recorder.discard(),
    },
    script: () => (pilot === "session" ? lines : null),
    deliver: (t) => {
      draft = t;
      offScript = false;
      problem = null;
    },
    uuid: () => (uuid ? uuid() : crypto.randomUUID()),
    now: () => (now ? now() : performance.now()),
  });
  let o = $state(op.get());
  const unsubscribe = op.subscribe((v) => (o = v));
  const notice = $derived(voiceNotice(o.outcome));

  /** Read the thread. Never throws: a first read that fails shows the outage; a later one only
   * marks what's shown as possibly behind, so a write that succeeded is never reported as failed. */
  async function load() {
    if (destroyed) return;
    failed = false;
    try {
      const t = await api.post(postId);
      if (destroyed) return;
      thread = t;
      stale = false;
      at = clockNow ? clockNow() : Date.now();
      if (t.author.id === employee.id) {
        markSeen(storage, t.id, t.latest_reply_at);
        onSeen?.();
      }
    } catch {
      if (destroyed) return;
      if (thread) stale = true;
      else failed = true;
    }
  }
  const onVisibility = () => hiddenStopsRecording(op);
  onMount(() => {
    void load();
    document.addEventListener("visibilitychange", onVisibility);
  });
  onDestroy(() => {
    destroyed = true;
    document.removeEventListener("visibilitychange", onVisibility);
    unsubscribe();
    op.dispose();
  });

  function fail(e: unknown, who: Employee) {
    if (e instanceof ApiError && e.status === 401) return onSignedOut?.(who);
    if (destroyed) return;
    if (e instanceof ApiError && e.detail === "not_in_script") offScript = true;
    else if (e instanceof ApiError && e.code === "busy") problem = { tone: "plain", title: BUSY, body: "" };
    else if (e instanceof ApiError && e.status === 403) problem = { tone: "plain", title: "Only a lead can do this.", body: "" };
    else if (e instanceof ApiError && e.status === 0) problem = { tone: "outage", title: "Couldn't reach ShopTalk on this computer.", body: "Check that it's running, then try again." };
    else problem = { tone: "outage", title: "That didn't go through.", body: "Try again." };
  }

  async function act(run: () => Promise<void>) {
    if (working) return;
    working = true;
    problem = null;
    const who = employee; // sent as this person, whoever is signed in when it settles
    try {
      await run();
    } catch (e) {
      fail(e, who);
    } finally {
      working = false;
    }
  }

  function send() {
    const text = draft.trim();
    if (!text || working || pilot === null || o.phase !== "idle") return;
    let sent = text;
    if (pilot === "session") {
      const line = scriptedLine(text, lines);
      if (line === null) {
        offScript = true;
        return;
      }
      sent = line;
    }
    offScript = false;
    void act(async () => {
      const added = await api.answer(postId, sent);
      if (destroyed) return;
      // Posted: show it now, so a failed refresh can't make it look unsent and invite a duplicate.
      draft = "";
      if (thread && !thread.answers.some((a) => a.id === added.id)) {
        thread = { ...thread, answers: [...thread.answers, added], answer_count: thread.answer_count + 1 };
      }
      await load();
    });
  }

  const vote = (a: Answer) =>
    act(async () => {
      const r = await api.vote(a.id);
      if (thread) thread = { ...thread, answers: thread.answers.map((x) => (x.id === a.id ? { ...x, votes: r.votes } : x)) };
    });
  const approve = (a: Answer) =>
    act(async () => {
      await api.approve(a.id);
      if (thread) thread = { ...thread, approved: true, answers: thread.answers.map((x) => ({ ...x, approved: x.id === a.id })) };
      await load();
    });
  const removeNote = (n: Note) =>
    act(async () => {
      await api.removeNote(n.note_id);
      if (thread) thread = { ...thread, notes: thread.notes.filter((x) => x.note_id !== n.note_id) };
    });
</script>

<section class="thread" aria-label={isTip ? "Tip" : "Question"}>
  <div class="thread-head">
    <button type="button" class="back" onclick={onBack}>‹ Board</button>
    <span class="st-status is-board">Simulated roles</span>
  </div>

  {#if failed}
    <TooLoud tone="outage" title={isTip ? "Couldn't load this tip." : "Couldn't load this question."} body="Check that ShopTalk is running, then try again." onRetry={load} />
  {:else if thread}
    <h2 class="qd st-user-text">{thread.question}</h2>
    <p class="who">{thread.author.name} · {roleName(thread.author.role)} · {ago(thread.created_at, at)}</p>
    <div class="tags">
      {#if thread.kind === "tip"}
        <span class="st-tag is-tip">Tip</span>
        <span class="st-tag is-unrated">Not rated</span>
      {:else}
        <span class="st-tag {severityClass(thread.severity)}">{SEVERITY[thread.severity]}</span>
      {/if}
      {#if thread.vehicle}<span class="ctx">{thread.vehicle}</span>{/if}
      {#if thread.job}<span class="ctx">{docTitle(docs, thread.job)}</span>{/if}
    </div>
    {#if thread.kind === "tip"}
      <p class="unrated">Board answers are coworkers' notes and are shown here only. ShopTalk doesn't use them in Ask.</p>
    {:else if thread.severity === "high"}
      <div class="gate st-panel is-caution">
        <strong>High severity</strong>
        Board answers are coworkers' notes and are shown here only. ShopTalk doesn't use them in Ask.
      </div>
    {/if}

    {#if answers.length === 0}
      <p class="empty">No answers yet.</p>
    {/if}
    {#each answers as a (a.id)}
      <AnswerCard
        answer={a}
        {lead}
        notes={notesFor(a.id)}
        {docs}
        now={at}
        busy={working}
        onVote={vote}
        onApprove={approve}
        onAddNote={(x) => (noting = x)}
        onRemoveNote={removeNote}
      />
    {/each}
  {/if}

  {#if stale}
    <div class="stale" role="status">
      <p>Couldn't refresh the thread.</p>
      <button type="button" class="st-btn" onclick={() => void load()}>Refresh</button>
    </div>
  {/if}
  {#if problem}
    <TooLoud tone={problem.tone} title={problem.title} body={problem.body} />
  {/if}
  {#if notice}
    <TooLoud tone={notice.tone} title={notice.title} body={notice.body} onRetry={() => op.dismiss()} />
  {/if}
  {#if offScript || o.outcome?.kind === "not_in_script"}
    <div class="off" role="status">
      <p>{OFF_SCRIPT}</p>
      <div class="lines" role="group" aria-label="Scripted lines">
        {#each lines as line (line.id)}
          <button type="button" class="st-chip" class:is-on={draft === line.text} onclick={() => ((draft = line.text), (offScript = false), op.dismiss())}>{line.text}</button>
        {/each}
      </div>
    </div>
  {/if}

  {#if thread}
    <form
      class="compose"
      onsubmit={(e) => {
        e.preventDefault();
        send();
      }}
    >
      <input class="st-input" type="text" aria-label="Your answer" placeholder="Write an answer…" autocomplete="off" bind:value={draft} oninput={() => (offScript = false)} />
      <MicButton
        phase={o.phase}
        latched={o.latched}
        label="Hold to say your answer"
        disabled={working}
        onPress={() => op.press()}
        onRelease={() => op.release()}
        onCancel={() => op.pointerCancel()}
        onLost={() => op.captureLost()}
      />
      <button type="submit" class="st-btn is-primary send" aria-label="Send answer" disabled={working || pilot === null || o.phase !== "idle" || !draft.trim()}>→</button>
    </form>
  {/if}

  {#if noting && thread}
    <NoteDialog
      {api}
      post={thread}
      answer={noting}
      {docs}
      onCancel={() => (noting = null)}
      onDone={(n) => {
        if (thread) thread = { ...thread, notes: [...thread.notes.filter((x) => x.note_id !== n.note_id), n] };
        noting = null;
      }}
      onSignedOut={() => onSignedOut?.(employee)}
    />
  {/if}
</section>

<style>
  .thread { display: flex; flex-direction: column; gap: var(--space-2); }
  .thread-head { display: flex; justify-content: space-between; align-items: center; }
  .back { background: none; border: 0; padding: 0; min-height: var(--size-touch); font: 600 12px/1.2 var(--font-sans); color: var(--ink-muted); cursor: pointer; }
  .qd { margin: 0; font: 700 16px/1.3 var(--font-sans); color: var(--ink); }
  .who { margin: 0; font: 400 11px/1.3 var(--font-sans); color: var(--ink-faint); }
  .tags { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .st-tag.is-tip, .st-tag.is-unrated { background: var(--surface-raised); color: var(--ink-muted); }
  .unrated { margin: 0; font: 400 12px/1.4 var(--font-sans); color: var(--ink-muted); }
  .ctx { font: 400 11px/1.2 var(--font-sans); padding: 4px 9px; border-radius: var(--radius-pill); background: var(--surface-raised); color: var(--ink-muted); border: 1px solid var(--line); }
  .stale { display: flex; justify-content: space-between; align-items: center; gap: var(--space-2); }
  .stale p { margin: 0; font: 400 12px/1.4 var(--font-sans); color: var(--ink-muted); }
  .empty { margin: 0; font: 400 12px/1.4 var(--font-sans); color: var(--ink-faint); }
  .off { display: flex; flex-direction: column; gap: var(--space-2); }
  .off p { margin: 0; font: 600 12px/1.4 var(--font-sans); color: var(--ink); }
  .lines { display: flex; flex-direction: column; gap: 6px; }
  .lines .st-chip { white-space: normal; text-align: left; border-radius: var(--radius-md); min-height: var(--size-touch); cursor: pointer; }
  .compose { position: sticky; bottom: 0; display: flex; gap: var(--space-2); align-items: center; margin: var(--space-2) calc(-1 * var(--space-4)) 0; padding: 10px var(--space-4) var(--space-4); background: var(--surface); border-top: 1px solid var(--line); }
  .compose .st-input { flex: 1; min-width: 0; }
  .send { width: var(--size-touch); padding: 0; font-size: 18px; }
</style>
