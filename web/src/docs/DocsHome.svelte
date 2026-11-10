<script lang="ts">
  // Docs home: search for people who know the word, systems for people who only know the area.
  // Shop safety is always a tile because it covers every vehicle.
  import type { DocSummary } from "../lib/types";
  import { plural, systemTiles } from "./docs";

  let {
    docs,
    vehicles,
    filter,
    onFilter,
    onSearch,
    onOpenSystem,
  }: {
    docs: DocSummary[];
    /** The vehicles that have documents, for the chips. */
    vehicles: string[];
    filter: string | null;
    onFilter: (v: string | null) => void;
    onSearch: (q: string) => void;
    onOpenSystem: (system: string) => void;
  } = $props();

  let q = $state("");
  const tiles = $derived(systemTiles(docs, filter));
  const chips = $derived<[string | null, string][]>([...vehicles.map((v): [string, string] => [v, v]), [null, "All vehicles"]]);
</script>

<div class="home">
  <form
    onsubmit={(e) => {
      e.preventDefault();
      if (q.trim()) onSearch(q.trim());
    }}
  >
    <input class="st-input is-search" type="search" aria-label="Search the documents" placeholder={docs.length ? `Search ${docs.length} documents…` : "Search the documents…"} autocomplete="off" bind:value={q} />
  </form>
  <div class="st-chips" role="group" aria-label="Vehicle">
    {#each chips as [v, label] (label)}
      <button type="button" class="st-chip" class:is-on={filter === v} aria-pressed={filter === v} onclick={() => onFilter(v)}>{label}</button>
    {/each}
  </div>
  <div class="st-tiles">
    {#each tiles as t (t.system)}
      <button type="button" class="st-tile" class:is-safety={t.safety} onclick={() => onOpenSystem(t.system)}>
        <b>{t.system}</b>
        <span>{t.safety ? `${plural(t.count, "doc")} · every vehicle` : plural(t.count, "job")}</span>
      </button>
    {/each}
  </div>
</div>

<style>
  .home { display: flex; flex-direction: column; gap: var(--space-3); }
  form { display: flex; }
  .st-input { flex: 1; min-width: 0; }
  .st-chip { cursor: pointer; font-family: inherit; }
  .st-tile { text-align: left; font: inherit; cursor: pointer; }
  .st-tile b, .st-tile span { display: block; }
</style>
