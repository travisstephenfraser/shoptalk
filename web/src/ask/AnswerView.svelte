<script lang="ts">
  import type { SavedQuestion } from "../lib/operation";
  import type { AskResponse, BoardPointer, Mode, Source } from "../lib/types";
  import Chooser from "./Chooser.svelte";
  import { BOARD_LINES, answerState, heroValue, sourcePath, unfinished, type Shown } from "./answer";

  let {
    outcome,
    pilot = "team",
    onAskAgain,
    onDone,
    onReask,
    onOpenPassage,
    onPostToBoard,
    onBrowseDocs,
    onOpenBoard,
    onChooseLine,
    posted = null,
  }: {
    outcome: Shown;
    /** A board post already made from this answer: shown as its pointer, so it isn't posted twice. */
    posted?: BoardPointer | null;
    pilot?: Mode;
    onAskAgain?: () => void;
    /** Clear this answer and go back to the empty Ask screen. */
    onDone?: () => void;
    onReask?: (q: SavedQuestion) => void;
    onOpenPassage?: (chunkId: string) => void;
    onPostToBoard?: (q: SavedQuestion, response: AskResponse) => void;
    onBrowseDocs?: (q: SavedQuestion) => void;
    onOpenBoard?: (postId: number) => void;
    onChooseLine?: () => void;
  } = $props();

  const state = $derived(answerState(outcome));
  const question = $derived(outcome.question);
  const response = $derived(outcome.kind === "answer" ? outcome.response : null);
  const sources = $derived(response?.sources ?? []);
  const first: Source | null = $derived(sources[0] ?? null);
  const synthetic = $derived(sources.some((s) => s.synthetic));
  const hero = $derived(response ? heroValue(response) : null);
  // ShopTalk matched the question to a document; say which vehicle that document is for, so a value
  // from the wrong car is never read as this one's. Shop-wide documents name no vehicle.
  const forVehicle = $derived(first && first.vehicle.toLowerCase() !== "all vehicles" ? first.vehicle : null);
  const quoted = $derived(new Set(sources.map((s) => s.section_body)));
  const warnings = $derived(
    (response?.warnings ?? []).filter((w) => !(state === "quoted_hazard" && quoted.has(w))),
  );
  const why = $derived(unfinished(outcome));
  const board = $derived(posted ?? response?.board ?? null);
</script>

<section class="answer" aria-label="Answer">
  <p class="st-heard">Heard: <b>"{question.text}"</b></p>

  {#if state === "error"}
    {#if why === "busy"}
      <span class="st-status is-board">Busy, try again in a moment.</span>
      <p class="body">ShopTalk is still finishing another question. Your question is kept.</p>
    {:else if why === "cancelled"}
      <span class="st-status is-board">Cancelled</span>
      <p class="body">You stopped this question. Your question is kept.</p>
    {:else}
      <span class="st-status is-danger">Couldn't reach the answer service</span>
      <p class="body">This isn't a no, it just didn't finish. Your question is kept.</p>
    {/if}
    <div class="st-actions">
      <button type="button" class="st-btn" onclick={() => onDone?.()}>Ask something else</button>
      <button type="button" class="st-btn is-primary" onclick={() => onAskAgain?.()}>Ask again</button>
    </div>
  {:else if state === "chooser" && response}
    <Chooser candidates={response.candidates} {question} {pilot} {onReask} {onOpenPassage} {onChooseLine} />
  {:else if (state === "none" || state === "none_board") && response}
    <span class="st-status is-caution">Not in your shop's documents</span>
    <p class="body">ShopTalk won't guess. Nothing in your shop's documents covers this question.</p>
    {#if board?.identical}
      <p class="pointer">
        <span class="st-status is-board">{BOARD_LINES[board.status]}</span>
        <span class="st-tag {board.severity === 'high' ? 'is-high' : 'is-level'}">{board.severity}</span>
      </p>
    {:else if board}
      <p class="pointer">
        <span class="st-source">A related question is on the board</span>
        <button type="button" class="link" onclick={() => onOpenBoard?.(board.post_id)}>View thread</button>
      </p>
    {/if}
    <p class="next">Next step</p>
    <div class="st-actions is-single">
      {#if board?.identical}
        <button type="button" class="st-btn is-primary" onclick={() => onOpenBoard?.(board.post_id)}>Open on board</button>
      {:else}
        <button type="button" class="st-btn is-primary" onclick={() => onPostToBoard?.(question, response)}>Post to board</button>
      {/if}
      <button type="button" class="st-btn" onclick={() => onDone?.()}>Ask something else</button>
    </div>
    <button type="button" class="link small" onclick={() => onBrowseDocs?.(question)}>Or browse docs yourself</button>
  {:else if response}
    {#if forVehicle}
      <p class="for">For the <b>{forVehicle}</b></p>
    {/if}
    {#if state === "quoted_hazard"}
      <span class="st-status is-safety"><span aria-hidden="true">⚠ </span>Safety rule, read word for word</span>
      {#each sources.length ? sources : [null] as s}
        <div class="st-panel is-signal">{s ? s.section_body : response.answer}</div>
      {/each}
    {:else if state === "quoted_steps"}
      <span class="st-status is-safety">Steps from the document, word for word</span>
      <ol class="st-panel is-plain steps">
        {#each sources as s (s.chunk_id)}
          <li><b>{s.section}</b> {s.section_body}</li>
        {/each}
      </ol>
    {:else if state === "fail"}
      <span class="st-status is-caution">Unconfirmed, closest passage</span>
      <div class="st-panel is-caution">{first ? first.section_body : response.answer}</div>
      <p class="st-source">Couldn't confirm a short answer, so here's the passage itself.</p>
    {:else}
      <div class="st-hero">
        {#if hero}
          <div class="st-hero-number">{hero.number}{" "}<span>{hero.unit}</span></div>
        {/if}
        {#if synthetic}<span class="synth">Invented test value</span>{/if}
        <p class="st-hero-line">{response.answer}</p>
      </div>
    {/if}

    {#if first}
      <p class="st-source">
        <button type="button" class="link" onclick={() => onOpenPassage?.(first.chunk_id)}><u>{sourcePath(first)}</u></button>
        {#if synthetic && state !== "pass"} <span class="synth">Invented test value</span>{/if}
      </p>
    {/if}

    {#each warnings as w}
      <div class="st-panel is-signal"><strong>Warning</strong>{w}</div>
    {/each}
  {/if}

  {#if response && state !== "error" && state !== "chooser" && state !== "none" && state !== "none_board"}
    <div class="st-actions is-single done">
      <button type="button" class="st-btn" onclick={() => onDone?.()}>Ask another question</button>
    </div>
  {/if}
</section>

<style>
  .answer { display: flex; flex-direction: column; align-items: stretch; gap: var(--space-2); }
  .answer > .st-status { align-self: flex-start; }
  .answer p { margin: 0; }
  .body { font: 400 14px/1.4 var(--font-sans); color: var(--ink-muted); }
  .pointer { display: flex; align-items: center; gap: var(--space-2); flex-wrap: wrap; }
  .steps { margin: 0; padding-left: 28px; display: flex; flex-direction: column; gap: 6px; }
  .steps b { display: block; font-weight: 700; }
  .synth { font: 800 9px/1.2 var(--font-sans); letter-spacing: .06em; text-transform: uppercase; color: var(--caution); }
  .st-hero .synth { align-self: flex-start; }
  .link { background: none; border: 0; padding: 0; font: inherit; color: var(--link); cursor: pointer; text-align: left; }
  .next { margin-top: var(--space-2) !important; font: 800 10px/1.2 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; color: var(--ink-faint); }
  .link.small { align-self: center; min-height: var(--size-touch); font-size: 12px; }
  .done { margin-top: var(--space-3); }
  .for { font: 600 12px/1.3 var(--font-sans); color: var(--ink-muted); }
  .for b { color: var(--ink); }
</style>
