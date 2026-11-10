<script lang="ts">
  import type { SavedQuestion } from "../lib/operation";
  import type { Candidate, Mode } from "../lib/types";
  import { chooserPlan } from "./answer";

  let {
    candidates,
    question,
    pilot = "team",
    onReask,
    onOpenPassage,
    onChooseLine,
  }: {
    candidates: Candidate[];
    question: SavedQuestion;
    pilot?: Mode;
    onReask?: (q: SavedQuestion) => void;
    onOpenPassage?: (chunkId: string) => void;
    onChooseLine?: () => void;
  } = $props();

  const plan = $derived(chooserPlan(candidates, question));
</script>

<div class="chooser">
  <h2 class="chooser-q">{plan.heading}</h2>
  <p class="st-source">Shop documents disagree on this. Tap the one you're working on.</p>
  <div class="st-tiles">
    {#each plan.tiles as tile (tile.candidate.chunk_id)}
      <button
        type="button"
        class="st-tile"
        onclick={() => (tile.reask ? onReask?.(tile.reask) : onOpenPassage?.(tile.candidate.chunk_id))}
      >
        <b>{tile.candidate.title}</b>
        <span>{tile.candidate.vehicle} · {tile.candidate.section}</span>
      </button>
    {/each}
  </div>
  {#if plan.needsNaming}
    {#if pilot === "session"}
      <p class="st-source">Tap a document to read it, then choose the scripted line that names the side or job.</p>
      <div class="st-actions is-single">
        <button type="button" class="st-btn" onclick={() => onChooseLine?.()}>Choose a scripted line</button>
      </div>
    {:else}
      <p class="st-source">Tap a document to read it, then ask again and name the side or the job, like front or rear.</p>
    {/if}
  {/if}
</div>

<style>
  .chooser { display: flex; flex-direction: column; gap: var(--space-2); }
  .chooser-q { margin: 0; font: 700 16px/1.3 var(--font-sans); color: var(--ink); }
  .chooser p { margin: 0; }
  .st-tile { height: auto; min-height: 74px; gap: var(--space-1); text-align: left; cursor: pointer; font: inherit; color: inherit; }
</style>
