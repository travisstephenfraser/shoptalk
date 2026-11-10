<script lang="ts">
  import { onDestroy, onMount, untrack } from "svelte";
  import type { Api } from "../lib/api";
  import { Operation, type InputMode, type OperationRecorder, type SavedQuestion } from "../lib/operation";
  import type { Session } from "../lib/session";
  import type { AskResponse, Mode } from "../lib/types";
  import AnswerView from "./AnswerView.svelte";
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
    onOpenPassage?: (chunkId: string) => void;
  } = $props();

  // The session object is fixed for the screen's lifetime; its state is followed by subscription.
  let s = $state(untrack(() => session.get()));
  $effect.pre(() => session.subscribe((v) => (s = v)));
  let pilot = $state<Mode | null>(null);
  let loadFailed = $state(false);
  let parts = $state<string[]>([]);
  let lines = $state<string[]>([]);
  let draft = $state("");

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

  function send() {
    op.ask(draft);
    if (op.get().phase === "asking") draft = "";
  }

  function reask(q: SavedQuestion) {
    session.setVehicle(q.context.vehicle);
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
  {#if pilot}
    <p class="pilot">{pilot === "session" ? "Pilot session · scripted" : "Team mode"}</p>
  {/if}

  <main class="body" aria-live="polite">
    {#if loadFailed}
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
        onReask={reask}
        onChooseLine={() => setMode("type")}
        {onOpenPassage}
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
      <p class="prompt">{s.mode === "voice" ? "Ask about the job in front of you." : "Type your question."}</p>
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
          <div class="lines" aria-label="Scripted lines">
            {#each lines as line (line)}
              <button type="button" class="st-chip" class:is-on={draft === line} onclick={() => (draft = line)}>{line}</button>
            {/each}
          </div>
        {:else if suggestions.length}
          <div class="st-chips" aria-label="Part names">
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
  .pilot { margin: 0; padding: var(--space-2) var(--space-4) 0; font: 700 10px/1.3 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; color: var(--ink-faint); }
  .body { flex: 1; display: flex; flex-direction: column; gap: var(--space-2); padding: var(--space-3) var(--space-4); overflow-y: auto; }
  .body p { margin: 0; }
  .prompt { font: 400 15px/1.35 var(--font-sans); color: var(--ink-faint); }
  .prompt.live { color: var(--ink); }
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
