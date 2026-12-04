<script lang="ts">
  // The docs library: search titles and passages, filter by vehicle and system, sort A to Z, by
  // recently updated (newest shop note) or by vehicle.
  import { onDestroy, onMount, untrack } from "svelte";
  import type { Api } from "../lib/api";
  import type { DocSummary, SearchHit } from "../lib/types";
  import { SHOP_NAME, dayLabel, docResults, highlight, type DocsUi } from "./flow";
  import { ICON } from "./icons";
  import Sheet from "./Sheet.svelte";

  let { api, docs, ui = $bindable(), clockNow, onOpen, onBack }: {
    api: Pick<Api, "search" | "docHistory">;
    docs: DocSummary[];
    ui: DocsUi;
    clockNow?: () => number;
    onOpen: (doc: string) => void;
    onBack: () => void;
  } = $props();

  let hits = $state<SearchHit[]>([]);
  let updated = $state<Record<string, string>>({});
  let timer: ReturnType<typeof setTimeout> | undefined;
  let asked = 0;

  // Each doc's newest note version, for "Updated" and the Recently updated sort.
  onMount(() => {
    for (const d of untrack(() => docs)) {
      api.docHistory(d.doc).then((h) => {
        const newest = h.versions[0]?.created_at;
        if (newest) updated = { ...updated, [d.doc]: newest };
      }, () => {});
    }
  });
  onDestroy(() => clearTimeout(timer));

  // Passage text is searched on the server, a moment after typing stops.
  $effect(() => {
    const q = ui.q.trim();
    clearTimeout(timer);
    const mine = ++asked;
    if (!q) {
      hits = [];
      return;
    }
    timer = setTimeout(() => {
      api.search(q).then((r) => mine === asked && (hits = r.results), () => {});
    }, 200);
  });

  const vehicles = $derived(["All", ...new Set(docs.map((d) => d.vehicle))]);
  const systems = $derived(["All", ...[...new Set(docs.map((d) => d.system))].sort()]);
  const results = $derived(docResults(docs, hits, updated, ui));
  const filtered = $derived(!!ui.q.trim() || ui.vehicle !== "All" || ui.system !== "All");
  const nice = (v: string) => (v === "All" ? "All docs" : v.toLowerCase() === "all vehicles" ? "All vehicles" : v);
  /** A chip reached by Tab scrolls fully into its row (Chrome leaves a half-visible one where it is). */
  const reveal = (e: FocusEvent) => (e.currentTarget as HTMLElement).scrollIntoView?.({ block: "nearest", inline: "nearest" });
</script>

<Sheet label="Docs" {onBack}>
  <h2 class="stitle">Docs</h2>
  <p class="detail">{SHOP_NAME}'s official documentation.</p>
  <label class="search">
    {@html ICON.search}
    <input type="search" placeholder="Search titles and steps" aria-label="Search docs" autocomplete="off" bind:value={ui.q} />
  </label>
  <div class="chips" role="group" aria-label="Vehicle">
    {#each vehicles as v (v)}
      <button type="button" class="chip" class:on={ui.vehicle === v} aria-pressed={ui.vehicle === v} onfocus={reveal} onclick={() => (ui.vehicle = v)}>{nice(v)}</button>
    {/each}
  </div>
  <div class="tools">
    <label class="sel">System
      <select bind:value={ui.system}>
        {#each systems as s (s)}<option value={s}>{s === "All" ? "All systems" : s}</option>{/each}
      </select>
    </label>
    <label class="sel">Sort
      <select bind:value={ui.sort}>
        <option value="az">A to Z</option>
        <option value="recent">Recently updated</option>
        <option value="vehicle">By vehicle</option>
      </select>
    </label>
  </div>
  <div class="results">
    <div class="count">
      <span>{results.length} {results.length === 1 ? "doc" : "docs"}{ui.q.trim() ? ` for "${ui.q.trim()}"` : ""}</span>
      {#if filtered}
        <button type="button" class="linkbtn" onclick={() => (ui = { ...ui, q: "", vehicle: "All", system: "All" })}>Clear</button>
      {/if}
    </div>
    {#if results.length === 0}
      <div class="empty"><b>No docs match</b>Try another word, or clear the filters.</div>
    {/if}
    {#each results as r (r.doc.doc)}
      <button type="button" class="card" onclick={() => onOpen(r.doc.doc)}>
        <div class="body">
          <div class="q">{#each highlight(r.doc.title, ui.q) as p, i (i)}{#if p.mark}<mark>{p.text}</mark>{:else}{p.text}{/if}{/each}</div>
          <div class="status">{#each highlight(`${nice(r.doc.vehicle)}, ${r.doc.system}`, ui.q) as p, i (i)}{#if p.mark}<mark>{p.text}</mark>{:else}{p.text}{/if}{/each}</div>
          {#if r.match}<div class="hit"><b>{r.match.where}:</b> {r.match.text}</div>{/if}
          <div class="meta-row">{r.updated ? `Updated ${dayLabel(r.updated, clockNow ? clockNow() : Date.now()).replace(/^(Today|Yesterday)$/, (d) => d.toLowerCase())}` : `${r.doc.steps} ${r.doc.steps === 1 ? "step" : "steps"}`}</div>
        </div>
        {@html ICON.chev}
      </button>
    {/each}
  </div>
</Sheet>

<style>
  .stitle { margin: 0; font: 800 26px/1.2 var(--font-sans); letter-spacing: -0.02em; color: var(--ink); }
  .detail { margin: 0; font: 400 13px/1.45 var(--font-sans); color: var(--ink-muted); }
  .search { display: flex; align-items: center; gap: 8px; min-height: 48px; padding: 0 14px; border-radius: 12px; border: 1px solid var(--line-strong); background: var(--surface); color: var(--ink-faint); }
  .search:focus-within { border-color: var(--signal); }
  .search input { flex: 1; min-width: 0; background: none; border: 0; outline: none; color: var(--ink); font: 400 15px var(--font-sans); }
  .search input::placeholder { color: var(--ink-faint); }
  .chips { display: flex; gap: 6px; overflow-x: auto; overflow-y: hidden; scrollbar-width: none; }
  .chips::-webkit-scrollbar { display: none; }
  .chip { flex: none; white-space: nowrap; min-height: 32px; padding: 0 12px; border-radius: 999px; border: 1px solid var(--line); background: var(--surface-raised); color: var(--ink-muted); font: 400 12px var(--font-sans); cursor: pointer; }
  .chip.on { background: var(--signal); border-color: var(--signal); color: var(--on-signal); font-weight: 700; }
  .tools { display: flex; gap: 8px; }
  .sel { flex: 1; display: flex; flex-direction: column; gap: 4px; font: 800 10px/1.2 var(--font-sans); letter-spacing: .1em; text-transform: uppercase; color: var(--ink-faint); }
  .sel select { min-height: 40px; padding: 0 10px; border-radius: 10px; border: 1px solid var(--line-strong); background: var(--surface); color: var(--ink); font: 600 13px var(--font-sans); letter-spacing: 0; text-transform: none; }
  .results { display: flex; flex-direction: column; gap: 8px; }
  .count { display: flex; justify-content: space-between; align-items: center; min-height: 32px; font: 400 12px/1.3 var(--font-sans); color: var(--ink-muted); }
  .linkbtn { background: none; border: 0; min-height: 32px; font: 600 12px/1 var(--font-sans); color: var(--signal); cursor: pointer; }
  .card { display: flex; align-items: center; gap: 12px; padding: 12px 14px; border-radius: 14px; background: var(--surface); border: 1px solid var(--line); text-align: left; width: 100%; color: var(--ink); cursor: pointer; }
  .card:hover { border-color: var(--line-strong); }
  .card :global(.chev) { flex: none; color: var(--ink-faint); }
  .body { display: flex; flex-direction: column; gap: 4px; flex: 1; min-width: 0; }
  .q { font: 600 14px/1.35 var(--font-sans); }
  .status { font: 500 12px/1.3 var(--font-sans); color: var(--ink-muted); }
  .hit { font: 400 12px/1.4 var(--font-sans); color: var(--ink-muted); }
  .hit b { color: var(--ink); font-weight: 600; }
  .meta-row { font: 400 11px/1.3 var(--font-sans); color: var(--ink-faint); }
  mark { background: var(--signal); color: var(--on-signal); border-radius: 3px; padding: 0 2px; }
  .empty { display: flex; flex-direction: column; align-items: center; gap: 8px; text-align: center; padding: 28px 12px; font: 400 14px/1.45 var(--font-sans); color: var(--ink-muted); }
  .empty b { color: var(--ink); font-size: 16px; }
</style>
