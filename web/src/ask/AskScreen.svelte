<script lang="ts">
  import { onDestroy, onMount, untrack } from "svelte";
  import type { Api } from "../lib/api";
  import { Operation, type InputMode, type OperationRecorder, type SavedQuestion } from "../lib/operation";
  import type { HistoryEntry, Session } from "../lib/session";
  import type { Highlight } from "../docs/docs";
  import type { AskResponse, Mode } from "../lib/types";
  import AnswerView from "./AnswerView.svelte";
  import HistoryList from "./HistoryList.svelte";
  import InputModeSwitch from "./InputModeSwitch.svelte";
  import PushToTalk from "./PushToTalk.svelte";
  import TooLoud from "./TooLoud.svelte";

  // The header (wordmark and vehicle chip) and the tabs live in the app shell (Shell.svelte).
  type AskApi = Pick<Api, "mode" | "vocabulary" | "script" | "ask" | "transcribe" | "cancel">;

  let {
    api,
    recorder,
    session,
    active = true,
    now,
    uuid,
    onPostToBoard,
    onBrowseDocs,
    onOpenBoard,
    onOpenPassage,
  }: {
    api: AskApi;
    recorder: OperationRecorder;
    session: Session;
    /** False while another tab is shown: a recording in progress is abandoned. */
    active?: boolean;
    now?: () => number;
    uuid?: () => string;
    onPostToBoard?: (q: SavedQuestion, response: AskResponse) => void;
    onBrowseDocs?: (q: SavedQuestion) => void;
    onOpenBoard?: (postId: number) => void;
    /** A source link or candidate: the chunk, and the citations to mark when the answer carries them. */
    onOpenPassage?: (chunkId: string, highlight?: Highlight) => void;
  } = $props();

  // The session object is fixed for the screen's lifetime; its state is followed by subscription.
  let s = $state(untrack(() => session.get()));
  $effect.pre(() => session.subscribe((v) => (s = v)));
  let pilot = $state<Mode | null>(null);
  let loadFailed = $state(false);
  let parts = $state<string[]>([]);
  let lines = $state<string[]>([]);
  let draft = $state("");
  let showHistory = $state(false);

  const ANSWERED = new Set(["PASS", "RERUN_PASS", "QUOTED"]);
  const op = new Operation({
    api: {
      ask: (r) => api.ask(r),
      transcribe: (id, wav) => api.transcribe(id, wav),
      cancel: (id) => api.cancel(id),
    },
    recorder: {
      start: (onLimit, onLevel) => recorder.start(onLimit, onLevel),
      stop: () => recorder.stop(),
      discard: () => recorder.discard(),
    },
    context: () => ({ vehicle: session.get().vehicle, job: session.get().job }),
    // Until the mode is known nothing can be sent (inputs are disabled); in session mode only the
    // catalog lines pass the on-device check.
    script: () => (pilot === "team" ? null : lines),
    onAnswer: (q, r) => {
      session.addHistory(q, r);
      const src = r.sources[0];
      if (src && ANSWERED.has(r.verdict) && !r.cancelled) session.setJob(src.document, src.vehicle);
    },
    uuid: () => (uuid ? uuid() : crypto.randomUUID()),
    now: () => (now ? now() : performance.now()),
  });
  let o = $state(op.get());

  const unsubscribe = op.subscribe((v) => (o = v));

  async function load() {
    loadFailed = false;
    try {
      const m = (await api.mode()).mode;
      if (m === "session") lines = (await api.script()).questions.map((l) => l.text);
      pilot = m;
    } catch {
      loadFailed = true;
      return;
    }
    api.vocabulary().then((v) => (parts = v.parts), () => {});
  }

  function stopRecording() {
    const p = op.get().phase;
    if (p === "requesting" || p === "recording") op.cancel(false);
  }
  function onVisibility() {
    if (document.visibilityState === "hidden") stopRecording();
  }
  // Leaving for another tab abandons a recording (the mic is shared with the board), but a question
  // already being transcribed or asked keeps going and its answer is here on return.
  $effect(() => {
    if (!active) untrack(stopRecording);
  });

  onMount(() => {
    void load();
    document.addEventListener("visibilitychange", onVisibility);
  });
  onDestroy(() => {
    document.removeEventListener("visibilitychange", onVisibility);
    unsubscribe();
    op.dispose();
  });

  const VOICE_ONLY = new Set(["too_loud", "voice_problem", "not_in_script"]);
  // Switching input abandons only a recording in progress; a question already being transcribed
  // or asked keeps going and its answer shows in either mode.
  function setMode(m: InputMode) {
    const p = op.get().phase;
    if (p === "requesting" || p === "recording") op.cancel(false);
    const out = op.get().outcome;
    if (out && VOICE_ONLY.has(out.kind)) op.dismiss();
    session.setMode(m);
  }

  // A source link opens the passage with this answer's citations, so the cited span can be marked.
  function openPassage(chunkId: string) {
    const r = o.outcome?.kind === "answer" ? o.outcome.response : null;
    const src = r?.sources.find((x) => x.chunk_id === chunkId);
    const cites = r?.citations.filter((c) => c.source_id === chunkId) ?? [];
    onOpenPassage?.(chunkId, src && cites.length ? { offset: src.citation_offset, citations: cites } : undefined);
  }

  function send() {
    op.ask(draft);
    if (op.get().phase === "asking") draft = "";
  }

  // A History row reopens its stored answer as it was asked: the saved question and scope, no new
  // request, and the session's vehicle and job left where they are.
  function reopen(e: HistoryEntry) {
    if (op.show(e.question, e.response)) showHistory = false;
  }

  // A chooser pick scopes this one question; the next question is matched afresh.
  function reask(q: SavedQuestion) {
    op.askWith({ ...q, context: { ...q.context, job: session.get().job } });
  }

  // Up to four part names from the documents, narrowed by the word being typed.
  const partial = $derived(/\S$/.test(draft) ? (draft.split(/\s+/).pop() ?? "").toLowerCase() : "");
  const suggestions = $derived.by(() => {
    const used = new Set(draft.toLowerCase().split(/\s+/));
    const pool = partial ? parts.filter((p) => p.startsWith(partial) && p !== partial) : parts.filter((p) => !used.has(p));
    return pool.slice(0, 4);
  });
  function complete(part: string) {
    draft = draft.slice(0, draft.length - partial.length) + part + " ";
  }

  const ready = $derived(pilot !== null);
  const idle = $derived(o.phase === "idle");
  const PROBLEMS = {
    denied: { tone: "plain", title: "The microphone is blocked.", body: "Allow it for this page in the browser, or type your question." },
    microphone: { tone: "plain", title: "Couldn't open the microphone.", body: "Check that one is connected, or type your question." },
    unavailable: { tone: "outage", title: "Voice isn't set up on this computer yet.", body: "Type your question instead." },
    network: { tone: "outage", title: "Couldn't reach ShopTalk on this computer.", body: "Check that it's running, then try again." },
    busy: { tone: "plain", title: "ShopTalk is still finishing another question.", body: "Try again in a moment." },
    failed: { tone: "outage", title: "Voice didn't work that time.", body: "Try again, or type your question." },
  } as const;
</script>

<div class="ask">
  {#if pilot === "session" || s.history.length > 0}
    <div class="top">
      {#if pilot === "session"}
        <p class="pilot">Pilot session, scripted</p>
      {/if}
      {#if s.history.length > 0}
        <button type="button" class="hist" aria-pressed={showHistory} onclick={() => (showHistory = !showHistory)}>
          {showHistory ? "Back to Ask" : `Recent (${s.history.length})`}
        </button>
      {/if}
    </div>
  {/if}

  <main class="body" aria-live="polite">
    {#if showHistory}
      <HistoryList entries={s.history} onOpen={reopen} canOpen={idle} {onOpenBoard} />
    {:else if loadFailed}
      <TooLoud tone="outage" title="Couldn't reach ShopTalk on this computer." body="Check that it's running, then try again." onRetry={load} />
    {:else if o.phase === "requesting"}
      <p class="prompt">Opening the microphone…</p>
    {:else if o.phase === "recording"}
      <p class="prompt live">Listening</p>
    {:else if o.phase === "stopping" || o.phase === "transcribing"}
      <p class="prompt">Writing down what you said…</p>
    {:else if o.phase === "asking" && o.asking}
      <p class="st-heard">Heard: <b>"{o.asking.text}"</b></p>
      <p class="prompt">Checking your shop's documents…</p>
    {:else if o.outcome?.kind === "answer" || o.outcome?.kind === "failed"}
      <AnswerView
        outcome={o.outcome}
        posted={o.outcome.kind === "answer" ? (s.posted[o.outcome.response.request_id] ?? null) : null}
        pilot={pilot ?? "team"}
        onAskAgain={() => op.retry()}
        onDone={() => op.dismiss()}
        onReask={reask}
        onChooseLine={() => setMode("type")}
        onOpenPassage={openPassage}
        {onPostToBoard}
        {onBrowseDocs}
        {onOpenBoard}
      />
    {:else if o.outcome?.kind === "too_loud"}
      <TooLoud onType={() => setMode("type")} onRetry={() => op.dismiss()} />
    {:else if o.outcome?.kind === "not_in_script" && o.outcome.via === "voice"}
      <TooLoud
        title="Say the scripted line again"
        body="That wasn't one of the scripted lines."
        onType={() => setMode("type")}
        onRetry={() => op.dismiss()}
      />
    {:else if o.outcome?.kind === "not_in_script"}
      <TooLoud tone="plain" title="Choose a scripted line" body="Only the scripted lines below can be asked in this session." />
    {:else if o.outcome?.kind === "voice_problem"}
      {@const p = PROBLEMS[o.outcome.reason]}
      <TooLoud tone={p.tone} title={p.title} body={p.body} onType={() => setMode("type")} onRetry={() => op.dismiss()} />
    {:else}
      <div class="guide">
        <h2>What do you need to know?</h2>
        <ol class="how">
          {#if s.mode === "voice"}
            <li>Hold the big button and ask out loud.</li>
            <li>Let go when you're done.</li>
          {:else if pilot === "session"}
            <li>Choose one of the scripted lines below.</li>
            <li>Send it with the arrow.</li>
          {:else}
            <li>Type the part or job, like <i>rear caliper bracket torque</i>.</li>
            <li>Send it with the arrow.</li>
          {/if}
          <li>ShopTalk answers from your shop's manuals, or tells you it can't.</li>
        </ol>
      </div>
    {/if}
  </main>

  <footer class="input">
    {#if !idle}
      <div class="st-actions is-single cancel">
        <button type="button" class="st-btn" onclick={() => op.cancel(true)}>Cancel</button>
      </div>
    {/if}
    <div class="switch"><InputModeSwitch mode={s.mode} onChange={setMode} /></div>
    {#if s.mode === "voice"}
      <PushToTalk
        phase={o.phase}
        latched={o.latched}
        level={o.level}
        disabled={!ready}
        onPress={() => op.press()}
        onRelease={() => op.release()}
        onCancel={() => op.pointerCancel()}
        onLost={() => op.captureLost()}
      />
    {:else}
      <div class="typed">
        <form
          class="type-row"
          onsubmit={(e) => {
            e.preventDefault();
            send();
          }}
        >
          <input class="st-input" type="text" aria-label="Question" placeholder={pilot === "session" ? "Choose a scripted line below" : "bracket bolt torque"} autocomplete="off" bind:value={draft} />
          <button class="st-btn is-primary send" type="submit" aria-label="Send" disabled={!ready || !idle}>→</button>
        </form>
        {#if pilot === "session"}
          <div class="lines" role="group" aria-label="Scripted lines">
            {#each lines as line (line)}
              <button type="button" class="st-chip" class:is-on={draft === line} onclick={() => (draft = line)}>{line}</button>
            {/each}
          </div>
        {:else if suggestions.length}
          <div class="st-chips" role="group" aria-label="Part names">
            {#each suggestions as part (part)}
              <button type="button" class="st-chip" onclick={() => complete(part)}>{part}</button>
            {/each}
          </div>
        {/if}
      </div>
    {/if}
  </footer>
</div>

<style>
  .ask { display: flex; flex-direction: column; flex: 1; background: var(--ground); }
  .top { display: flex; justify-content: space-between; align-items: center; gap: var(--space-2); padding-right: var(--space-4); }
  .hist { margin-left: auto; background: none; border: 0; padding: 0 4px; min-height: var(--size-touch); font: 600 11px/1.2 var(--font-sans); color: var(--link); cursor: pointer; }
  .pilot { margin: 0; padding: var(--space-2) var(--space-4) 0; font: 700 10px/1.3 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; color: var(--ink-faint); }
  .body { flex: 1; display: flex; flex-direction: column; gap: var(--space-2); padding: var(--space-3) var(--space-4); overflow-y: auto; }
  .body p { margin: 0; }
  .prompt { font: 400 15px/1.35 var(--font-sans); color: var(--ink-faint); }
  .prompt.live { color: var(--ink); }
  .guide { display: flex; flex-direction: column; gap: var(--space-3); margin-top: var(--space-4); }
  .guide h2 { margin: 0; font: 700 22px/1.2 var(--font-sans); color: var(--ink); }
  .how { margin: 0; padding: 0; list-style: none; counter-reset: how; display: flex; flex-direction: column; gap: var(--space-2); }
  .how li { counter-increment: how; display: flex; gap: var(--space-2); align-items: baseline; font: 400 14px/1.4 var(--font-sans); color: var(--ink-muted); }
  .how li::before { content: counter(how); flex: none; width: 20px; height: 20px; border-radius: 50%; background: var(--surface-raised); color: var(--ink); font: 800 11px/20px var(--font-sans); text-align: center; }
  .how i { color: var(--ink); font-style: normal; font-weight: 600; }
  .input { display: flex; flex-direction: column; gap: var(--space-2); }
  .cancel { padding: 0 var(--space-4); }
  .switch { display: flex; justify-content: center; }
  .typed { display: flex; flex-direction: column; gap: var(--space-2); padding: var(--space-2) var(--space-4) var(--space-4); background: var(--surface); border-top: 1px solid var(--line); }
  .type-row { display: flex; gap: var(--space-2); align-items: stretch; }
  .type-row .st-input { flex: 1; min-width: 0; }
  .send { width: var(--size-button); padding: 0; font-size: 18px; }
  .st-chip { cursor: pointer; }
  .lines { display: flex; flex-direction: column; gap: 6px; }
  .lines .st-chip { white-space: normal; text-align: left; border-radius: var(--radius-md); min-height: var(--size-touch); }
</style>
