<script lang="ts">
  // The newest answer in the Ask feed, expanded: what was asked, which vehicle the document is for,
  // the one checked value large, the answer line, and the source passage. A question the documents
  // don't cover is shown by MissCard instead.
  import type { SavedQuestion } from "../lib/operation";
  import type { Mode, Source } from "../lib/types";
  import Chooser from "./Chooser.svelte";
  import { answerState, heroValue, sourcePath, unfinished, type Shown } from "./answer";

  let {
    outcome,
    pilot = "team",
    onAskAgain,
    onDone,
    onReask,
    onOpenPassage,
    onChooseLine,
  }: {
    outcome: Shown;
    pilot?: Mode;
    onAskAgain?: () => void;
    /** Clear this answer. */
    onDone?: () => void;
    onReask?: (q: SavedQuestion) => void;
    onOpenPassage?: (chunkId: string) => void;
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
</script>

<section class="latest" aria-label="Answer">
  <p class="asked st-user-text">You asked <b>"{question.text}"</b></p>

  {#if state === "error"}
    {#if why === "busy"}
      <span class="badge plain">Busy, try again in a moment</span>
      <p class="detail">ShopTalk is still finishing another question. Your question is kept.</p>
    {:else if why === "cancelled"}
      <span class="badge plain">Cancelled</span>
      <p class="detail">You stopped this question. Your question is kept.</p>
    {:else}
      <span class="badge danger">Couldn't reach the answer service</span>
      <p class="detail">This isn't a no, it just didn't finish. Your question is kept.</p>
    {/if}
    <div class="choice">
      <button type="button" class="btn ghost" onclick={() => onDone?.()}>Dismiss</button>
      <button type="button" class="btn primary" onclick={() => onAskAgain?.()}>Ask again</button>
    </div>
  {:else if state === "chooser" && response}
    <Chooser candidates={response.candidates} {question} {pilot} {onReask} {onOpenPassage} {onChooseLine} />
  {:else if response}
    {#if forVehicle}
      <p class="for">For the {forVehicle}</p>
    {/if}
    {#if state === "quoted_hazard"}
      <span class="badge signal"><span aria-hidden="true">⚠ </span>Safety rule, read word for word</span>
      {#each sources.length ? sources : [null] as s}
        <div class="panel signal">{s ? s.section_body : response.answer}</div>
      {/each}
    {:else if state === "quoted_steps"}
      <span class="badge signal">Steps from the document, word for word</span>
      <ol class="panel steps">
        {#each sources as s (s.chunk_id)}
          <li><b>{s.section}</b> {s.section_body}</li>
        {/each}
      </ol>
    {:else if state === "fail"}
      <span class="badge caution">Unconfirmed, closest passage</span>
      <div class="panel caution">{first ? first.section_body : response.answer}</div>
      <p class="detail">Couldn't confirm a short answer, so here's the passage itself.</p>
    {:else if hero}
      <div class="hero">{hero.number}<span>{" " + hero.unit}</span></div>
      <p class="detail">{response.answer}</p>
    {:else}
      <p class="big">{response.answer}</p>
    {/if}

    {#if synthetic}<span class="synth">Invented test value</span>{/if}

    {#if first}
      <button type="button" class="src" onclick={() => onOpenPassage?.(first.chunk_id)}>{sourcePath(first)}</button>
    {/if}

    {#each warnings as w}
      <div class="panel signal"><strong>Warning</strong> {w}</div>
    {/each}
  {/if}
</section>

<style>
  .latest { display: flex; flex-direction: column; gap: 8px; padding: 12px 4px 0; }
  .latest p { margin: 0; }
  .asked { font: 400 13px/1.4 var(--font-sans); color: var(--ink-muted); }
  .asked b { color: var(--ink); font-weight: 600; }
  .for { font: 600 12px/1.3 var(--font-sans); color: var(--ink); }
  .hero { font: 800 56px/1 var(--font-sans); letter-spacing: -0.03em; color: var(--signal); font-variant-numeric: tabular-nums; }
  .hero span { font-size: 22px; letter-spacing: 0; }
  .big { font: 700 21px/1.35 var(--font-sans); letter-spacing: -0.01em; color: var(--ink); text-wrap: pretty; }
  .detail { font: 400 14px/1.45 var(--font-sans); color: var(--ink-muted); }
  .src { align-self: flex-start; background: none; border: 0; padding: 0; min-height: 28px; font: 500 12px/1.3 var(--font-sans); color: var(--signal); text-align: left; text-decoration: underline; text-decoration-color: color-mix(in srgb, var(--signal) 40%, transparent); text-underline-offset: 3px; cursor: pointer; }
  .badge { align-self: flex-start; padding: 4px 8px; border-radius: 6px; background: var(--caution-soft); color: var(--caution); font: 800 10px/1.3 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; }
  /* Yellow is definitive (a rule or steps read word for word); orange is not (the default). */
  .badge.signal { background: var(--signal); color: var(--on-signal); }
  .badge.plain { background: var(--surface-raised); color: var(--ink-muted); }
  .badge.danger { background: var(--danger-soft); color: var(--danger); }
  .synth { align-self: flex-start; font: 800 9px/1.2 var(--font-sans); letter-spacing: .06em; text-transform: uppercase; color: var(--caution); }
  .panel { padding: 12px 14px; border-radius: 12px; background: var(--surface); border: 1px solid var(--line); font: 400 14px/1.45 var(--font-sans); color: var(--ink); }
  .panel.signal { border-color: var(--signal); }
  .panel.caution { border-color: var(--caution); }
  .steps { margin: 0; padding-left: 32px; display: flex; flex-direction: column; gap: 6px; }
  .steps b { display: block; font-weight: 700; }
  .choice { display: flex; gap: 8px; padding-top: 4px; }
  .btn { display: flex; align-items: center; justify-content: center; min-height: 50px; padding: 0 16px; border-radius: 12px; border: 1px solid var(--line-strong); background: var(--surface-raised); font: 700 14px/1 var(--font-sans); color: var(--ink); cursor: pointer; }
  .btn.primary { flex: 1; background: var(--signal); border-color: var(--signal); color: var(--on-signal); }
  .btn.ghost { background: transparent; color: var(--ink-muted); padding: 0 18px; }
</style>
