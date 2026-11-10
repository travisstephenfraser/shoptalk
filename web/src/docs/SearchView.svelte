<script lang="ts">
  // Search over every section. When nothing matches all the terms it says so, then lists the
  // related sections the backend found.
  import type { Api } from "../lib/api";
  import type { DocSummary, SearchHit, SearchResponse } from "../lib/types";
  import TooLoud from "../ask/TooLoud.svelte";
  import { docTitle } from "../board/board";

  let {
    api,
    q,
    vehicle,
    docs,
    onBack,
    onSearch,
    onOpenHit,
  }: {
    api: Pick<Api, "search">;
    q: string;
    vehicle: string | null;
    docs: DocSummary[];
    onBack: () => void;
    onSearch: (q: string, vehicle: string | null) => void;
    onOpenHit: (hit: SearchHit) => void;
  } = $props();

  let draft = $state("");
  let result = $state<SearchResponse | null>(null);
  let failed = $state(false);
  let run = 0;

  async function load(query: string, v: string | null) {
    const mine = ++run;
    failed = false;
    result = null;
    try {
      const r = await api.search(query, v ?? undefined);
      if (mine === run) result = r;
    } catch {
      if (mine === run) failed = true;
    }
  }
  $effect(() => {
    const query = q;
    const v = vehicle;
    draft = query;
    void load(query, v);
  });
</script>

{#snippet hit(h: SearchHit)}
  <button type="button" class="hit" onclick={() => onOpenHit(h)}>
    <span class="t">{h.section}</span>
    <span class="m">{docTitle(docs, h.doc)}</span>
    <span class="snip">{h.snippet}</span>
    {#if h.synthetic}<span class="synth">Invented test value</span>{/if}
  </button>
{/snippet}

<div class="search">
  <button type="button" class="back" onclick={onBack}>‹ Docs</button>
  <form
    onsubmit={(e) => {
      e.preventDefault();
      if (draft.trim()) onSearch(draft.trim(), vehicle);
    }}
  >
    <input class="st-input is-search" type="search" aria-label="Search the documents" autocomplete="off" bind:value={draft} />
  </form>
  {#if vehicle}
    <div class="st-chips" role="group" aria-label="Vehicle">
      <span class="st-chip is-on">{vehicle}</span>
      <button type="button" class="st-chip" onclick={() => onSearch(q, null)}>All vehicles</button>
    </div>
  {/if}
  {#if failed}
    <TooLoud tone="outage" title="Couldn't search the documents." body="Check that ShopTalk is running, then try again." onRetry={() => load(q, vehicle)} />
  {:else if result}
    {#each result.searched_for as w (w.term)}
      <p class="searched-for">Searched for "{w.term}" as: {w.means.join(", ")}</p>
    {/each}
    {#if result.results.length === 0}
      <p class="none">No section matches all search terms</p>
      {#if result.related.length}
        <h3 class="lbl">Related sections</h3>
      {/if}
      {#each result.related as h (h.chunk_id)}{@render hit(h)}{/each}
    {:else}
      {#each result.results as h (h.chunk_id)}{@render hit(h)}{/each}
    {/if}
  {:else}
    <p class="none quiet">Searching…</p>
  {/if}
</div>

<style>
  .search { display: flex; flex-direction: column; gap: var(--space-2); padding-bottom: var(--space-4); }
  .back { align-self: flex-start; background: none; border: 0; padding: 0; min-height: var(--size-touch); font: 600 12px/1.2 var(--font-sans); color: var(--link); cursor: pointer; }
  form { display: flex; }
  .st-input { flex: 1; min-width: 0; }
  .st-chips::after { display: none; }
  button.st-chip { cursor: pointer; font-family: inherit; }
  .none { margin: 0; font: 700 13px/1.4 var(--font-sans); color: var(--ink); }
  .none.quiet { font-weight: 400; color: var(--ink-faint); }
  .searched-for { margin: 0; font: 400 12px/1.4 var(--font-sans); color: var(--ink-muted); }
  .lbl { margin: var(--space-2) 0 0; font: 800 10px/1.2 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; color: var(--ink-faint); }
  .hit { display: flex; flex-direction: column; gap: 3px; align-items: flex-start; text-align: left; font: inherit; cursor: pointer; padding: 10px 12px; box-sizing: border-box; width: 100%; border-radius: var(--radius-md); background: var(--surface); border: 1px solid var(--line); }
  .hit .t { font: 700 13px/1.25 var(--font-sans); color: var(--ink); }
  .hit .m { font: 400 10px/1.3 var(--font-sans); color: var(--ink-faint); }
  .hit .snip { font: 400 12px/1.4 var(--font-sans); color: var(--ink-muted); }
  .synth { font: 800 9px/1.2 var(--font-sans); letter-spacing: .06em; text-transform: uppercase; color: var(--caution); }
</style>
