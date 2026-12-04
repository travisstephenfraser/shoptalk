<script lang="ts">
  // After approving, when the question fits more than one of the shop's documents: ShopTalk
  // suggests the best match from its own document search (no model), and the lead confirms it with
  // one tap, picks another, or leaves it out. A suggestion never files a note by itself: a note on
  // the wrong vehicle's document would be read as that vehicle's rule.
  import type { DocSummary } from "../lib/types";
  import Sheet from "./Sheet.svelte";

  let { question, targets, suggested = null, busy = false, onPick, onSkip }: {
    question: string;
    /** Best match first. */
    targets: DocSummary[];
    suggested?: DocSummary | null;
    busy?: boolean;
    onPick: (doc: DocSummary) => void;
    onSkip: () => void;
  } = $props();

  const others = $derived(suggested ? targets.filter((d) => d.doc !== suggested.doc) : targets);
</script>

<Sheet label="Add it to Docs" back="Not now" onBack={onSkip} foot={suggested ? fileFoot : undefined}>
  <span class="eyebrow">Approved</span>
  <h2 class="stitle">Which doc does it belong in?</h2>
  {#if suggested}
    <p class="detail st-user-text">"{question}" fits more than one doc. This one matches it best. Check it, or pick another.</p>
    <button type="button" class="card best" disabled={busy} onclick={() => onPick(suggested)}>
      <span class="tag">Best match</span>
      <b>{suggested.title}</b><span>{suggested.vehicle}, {suggested.system}</span>
    </button>
    {#if others.length}<p class="or">Or pick another</p>{/if}
  {:else}
    <p class="detail st-user-text">"{question}" fits more than one doc. Pick one so the next person finds it there.</p>
  {/if}
  {#each others as d (d.doc)}
    <button type="button" class="card" disabled={busy} onclick={() => onPick(d)}>
      <b>{d.title}</b><span>{d.vehicle}, {d.system}</span>
    </button>
  {/each}
</Sheet>

{#snippet fileFoot()}
  {#if suggested}
    <button type="button" class="btn ok" disabled={busy} onclick={() => onPick(suggested)}>File under {suggested.title}</button>
  {/if}
{/snippet}

<style>
  .eyebrow { font: 800 10px/1.2 var(--font-sans); letter-spacing: .1em; text-transform: uppercase; color: var(--ok); }
  .stitle { margin: 0; font: 800 24px/1.2 var(--font-sans); letter-spacing: -0.02em; color: var(--ink); }
  .detail { margin: 0; font: 400 13px/1.45 var(--font-sans); color: var(--ink-muted); }
  .or { margin: 4px 0 0; font: 700 11px/1.2 var(--font-sans); letter-spacing: .06em; text-transform: uppercase; color: var(--ink-faint); }
  .card { display: flex; flex-direction: column; gap: 4px; padding: 12px 14px; border-radius: 14px; background: var(--surface); border: 1px solid var(--line); text-align: left; color: var(--ink); cursor: pointer; }
  .card.best { border-color: var(--ok); background: var(--ok-soft); }
  .card b { font: 600 14px/1.35 var(--font-sans); }
  .card span { font: 500 12px/1.3 var(--font-sans); color: var(--ink-muted); }
  .card .tag { align-self: flex-start; font: 800 9px/1.2 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; color: var(--ok); }
  .btn { display: flex; align-items: center; justify-content: center; min-height: 50px; border-radius: 12px; border: 0; font: 700 14px/1 var(--font-sans); width: 100%; cursor: pointer; padding: 0 12px; }
  .btn.ok { background: var(--ok); color: #0f2216; }
  .btn:disabled { opacity: .45; cursor: default; }
</style>
