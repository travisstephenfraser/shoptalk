<script lang="ts">
  // The lead's pile of answers set aside for later. Check it now puts one back on top of the stack.
  import { onMount } from "svelte";
  import type { Api } from "../lib/api";
  import type { Post, Thread } from "../lib/types";
  import { sortAnswers } from "../board/board";
  import Sheet from "./Sheet.svelte";

  let { api, items, onReview, onBack }: {
    api: Pick<Api, "post">;
    items: Post[];
    onReview: (post: Post) => void;
    onBack: () => void;
  } = $props();

  let threads = $state<Record<number, Thread>>({});
  onMount(() => {
    for (const p of items) api.post(p.id).then((t) => (threads = { ...threads, [p.id]: t }), () => {});
  });
  function sub(p: Post): string {
    const a = threads[p.id] ? sortAnswers(threads[p.id].answers)[0] : null;
    if (!a) return "";
    return p.kind === "tip" ? a.text : `${a.author.name} answered: ${a.text}`;
  }
</script>

<Sheet label="Saved for later" {onBack}>
  <span class="eyebrow">Set aside</span>
  <h2 class="stitle">Saved for later</h2>
  <p class="detail">These wait here until you're ready. They aren't saved for everyone until you check them.</p>
  {#each items as p (p.id)}
    <div class="later-item">
      <div class="q st-user-text">{p.kind === "tip" ? `Tip from ${p.author.name}` : p.question}</div>
      {#if sub(p)}<p class="st-user-text">{sub(p)}</p>{/if}
      <button type="button" class="btn outline" onclick={() => onReview(p)}>Check it now</button>
    </div>
  {:else}
    <p class="detail">Nothing set aside.</p>
  {/each}
</Sheet>

<style>
  .eyebrow { font: 800 10px/1.2 var(--font-sans); letter-spacing: .1em; text-transform: uppercase; color: var(--ink-muted); }
  .stitle { margin: 0; font: 800 26px/1.2 var(--font-sans); letter-spacing: -0.02em; color: var(--ink); }
  .detail { margin: 0; font: 400 13px/1.45 var(--font-sans); color: var(--ink-muted); }
  .later-item { display: flex; flex-direction: column; gap: 8px; padding: 14px; border-radius: 14px; background: var(--surface); border: 1px solid var(--line); }
  .later-item .q { font: 600 15px/1.35 var(--font-sans); color: var(--ink); }
  .later-item p { margin: 0; font: 400 13px/1.4 var(--font-sans); color: var(--ink-muted); }
  .btn { display: flex; align-items: center; justify-content: center; min-height: 50px; border-radius: 12px; font: 700 14px/1 var(--font-sans); width: 100%; cursor: pointer; }
  .btn.outline { background: transparent; border: 1px solid var(--signal); color: var(--signal); }
</style>
