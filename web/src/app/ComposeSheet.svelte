<script lang="ts">
  // Answering a coworker: hold to say the answer (transcribed into the field, never asked), or type
  // it. In a scripted session the approved reply lines are offered instead of free text.
  import { onDestroy, onMount, untrack } from "svelte";
  import { ApiError, type Api } from "../lib/api";
  import type { OperationRecorder } from "../lib/operation";
  import type { Answer, Mode, Post, ScriptLine } from "../lib/types";
  import { boardVoice, hiddenStopsRecording, voiceNotice } from "../board/board";
  import Sheet from "./Sheet.svelte";
  import { ICON } from "./icons";

  let {
    api,
    recorder,
    post,
    mode,
    now,
    uuid,
    onDone,
    onCancel,
  }: {
    api: Pick<Api, "answer" | "transcribe" | "cancel" | "script">;
    recorder: OperationRecorder;
    post: Post;
    mode: Mode | null;
    now?: () => number;
    uuid?: () => string;
    onDone: (answer: Answer) => void;
    onCancel: () => void;
  } = $props();

  let draft = $state("");
  let problem = $state<string | null>(null);
  let busy = $state(false);
  let lines = $state<ScriptLine[] | null>(null);

  const op = boardVoice({
    api: { transcribe: (id, wav) => api.transcribe(id, wav), cancel: (id) => api.cancel(id) },
    recorder: untrack(() => recorder),
    script: () => lines,
    deliver: (text) => (draft = text),
    uuid: () => (uuid ? uuid() : crypto.randomUUID()),
    now: () => (now ? now() : performance.now()),
  });
  let o = $state(op.get());
  const off = op.subscribe((v) => (o = v));
  const onVisibility = () => hiddenStopsRecording(op);
  onMount(() => {
    if (untrack(() => mode) === "session") api.script().then((s) => (lines = s.board_replies), () => {});
    document.addEventListener("visibilitychange", onVisibility);
  });
  onDestroy(() => {
    document.removeEventListener("visibilitychange", onVisibility);
    off();
    op.dispose();
  });

  const live = $derived(o.phase === "recording");
  const working = $derived(o.phase === "stopping" || o.phase === "transcribing");
  const notice = $derived(voiceNotice(o.outcome));
  const isKey = (e: KeyboardEvent) => e.key === " " || e.key === "Enter";

  async function submit() {
    const text = draft.trim();
    if (!text || busy) return;
    busy = true;
    problem = null;
    try {
      onDone(await api.answer(post.id, text));
    } catch (e) {
      problem = e instanceof ApiError && e.detail === "not_in_script"
        ? "Choose one of the scripted replies."
        : e instanceof ApiError && e.status === 404 ? "That question was taken back." : "Couldn't send your answer. Try again.";
    } finally {
      busy = false;
    }
  }
</script>

<Sheet label="Answer a question" back="Cancel" onBack={onCancel}>
  <span class="eyebrow">Answering {post.author.name}</span>
  <h2 class="stitle st-user-text">{post.question}</h2>
  <button
    type="button"
    class="rec"
    class:live
    disabled={working}
    onpointerdown={(e) => {
      if (e.button !== 0) return;
      e.preventDefault();
      try {
        e.currentTarget.setPointerCapture?.(e.pointerId);
      } catch {
        /* no capture for this pointer */
      }
      op.press();
    }}
    onpointerup={() => op.release()}
    onpointercancel={() => op.pointerCancel()}
    onlostpointercapture={() => op.captureLost()}
    onkeydown={(e) => {
      if (!isKey(e)) return;
      e.preventDefault();
      if (!e.repeat) op.press();
    }}
    onkeyup={(e) => {
      if (!isKey(e)) return;
      e.preventDefault();
      op.release();
    }}
    oncontextmenu={(e) => e.preventDefault()}
  >
    {#if live}
      <span class="meter" aria-hidden="true">{#each [0, 1, 2, 3, 4, 5, 6] as i (i)}<i style="animation-delay:{i * 0.09}s"></i>{/each}</span>
      {o.latched ? "Recording. Tap when done." : "Listening. Let go when done."}
    {:else if working}
      Writing down what you said…
    {:else}
      {@html ICON.mic}Hold to say your answer
    {/if}
  </button>
  {#if notice}
    <p class="note" role="status"><b>{notice.title}</b> {notice.body}</p>
  {/if}
  {#if lines}
    <div class="lines" role="group" aria-label="Scripted replies">
      {#each lines as l (l.id)}
        <button type="button" class="chip" class:on={draft === l.text} onclick={() => (draft = l.text)}>{l.text}</button>
      {/each}
    </div>
  {:else}
    <textarea placeholder="Or type your answer" aria-label="Your answer" bind:value={draft}></textarea>
  {/if}
  <p class="detail">{post.author.name} sees it right away. A lead checks it before it's saved for everyone.</p>
  {#if problem}<p class="problem" role="alert">{problem}</p>{/if}
  {#snippet foot()}
    <button type="button" class="btn ok" disabled={!draft.trim() || busy} onclick={submit}>{busy ? "Sending…" : "Send answer"}</button>
  {/snippet}
</Sheet>

<style>
  .eyebrow { font: 800 10px/1.2 var(--font-sans); letter-spacing: .1em; text-transform: uppercase; color: var(--ok); }
  .stitle { margin: 0; font: 800 26px/1.2 var(--font-sans); letter-spacing: -0.02em; color: var(--ink); text-wrap: balance; }
  .rec { display: flex; align-items: center; justify-content: center; gap: 10px; min-height: 56px; border-radius: 14px; border: 0; background: var(--ok); color: #0f2216; font: 800 15px/1 var(--font-sans); touch-action: none; user-select: none; -webkit-user-select: none; cursor: pointer; }
  .rec.live { background: var(--caution); color: var(--on-signal); }
  .rec:disabled { opacity: .7; cursor: default; }
  .meter { display: flex; gap: 3px; align-items: center; height: 22px; }
  .meter i { width: 4px; border-radius: 2px; background: currentColor; animation: bar .7s ease-in-out infinite alternate; }
  @keyframes bar { from { height: 5px; } to { height: 22px; } }
  textarea { width: 100%; min-height: 130px; resize: vertical; border-radius: 12px; border: 2px solid var(--ok); background: var(--surface); color: var(--ink); font: 400 16px/1.5 var(--font-sans); padding: 12px 14px; }
  textarea::placeholder { color: var(--ink-faint); }
  textarea:focus-visible { outline: none; }
  .detail { margin: 0; font: 400 13px/1.45 var(--font-sans); color: var(--ink-muted); }
  .note, .problem { margin: 0; font: 400 13px/1.4 var(--font-sans); color: var(--ink); }
  .problem { color: var(--caution); }
  .lines { display: flex; flex-direction: column; gap: 6px; }
  .chip { text-align: left; min-height: 40px; padding: 8px 12px; border-radius: 10px; border: 1px solid var(--line); background: var(--surface-raised); color: var(--ink-muted); font: 400 13px/1.3 var(--font-sans); cursor: pointer; }
  .chip.on { background: var(--ok); border-color: var(--ok); color: #0f2216; font-weight: 700; }
  .btn { display: flex; align-items: center; justify-content: center; min-height: 50px; border-radius: 12px; border: 0; font: 700 14px/1 var(--font-sans); width: 100%; cursor: pointer; }
  .btn.ok { background: var(--ok); color: #0f2216; }
  .btn:disabled { opacity: .45; cursor: default; }
  @media (prefers-reduced-motion: reduce) { .meter i { animation: none; height: 14px; } }
</style>
