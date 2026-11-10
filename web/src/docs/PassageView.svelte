<script lang="ts">
  // The full passage: every section of the document in order, scrolled to the cited section, which
  // takes focus. When it was opened from an answer, the cited span is marked in that section only,
  // found through the offset and verified against the quoted text first; an unverifiable span is
  // not marked.
  import { onMount, tick } from "svelte";
  import type { Api } from "../lib/api";
  import type { DocDetail } from "../lib/types";
  import TooLoud from "../ask/TooLoud.svelte";
  import { SYNTHETIC_BANNER, TYPE_LABEL, citedRanges, segments, typeClass, type Highlight } from "./docs";

  let {
    api,
    docId,
    chunk,
    highlight,
    onBack,
    onOpenDoc,
  }: {
    api: Pick<Api, "doc">;
    docId: string;
    chunk: string;
    highlight?: Highlight;
    onBack: () => void;
    onOpenDoc: () => void;
  } = $props();

  let doc = $state<DocDetail | null>(null);
  let failed = $state(false);
  let cited = $state<HTMLElement | null>(null);

  async function load() {
    failed = false;
    try {
      doc = await api.doc(docId);
    } catch {
      failed = true;
      return;
    }
    await tick();
    cited?.scrollIntoView?.({ block: "start" });
    cited?.focus({ preventScroll: true });
  }
  onMount(() => void load());

  const section = $derived(doc?.sections.find((s) => s.chunk_id === chunk) ?? null);
  const segs = $derived(
    section ? segments(section.body, highlight ? citedRanges(section.body, highlight.citations, chunk, highlight.offset) : []) : [],
  );
</script>

<div class="passage">
  <button type="button" class="back" onclick={onBack}>‹ {doc ? doc.title : "Document"}</button>
  {#if failed}
    <TooLoud tone="outage" title="Couldn't open that passage." body="Check that ShopTalk is running, then try again." onRetry={load} />
  {:else if doc}
    {#if doc.synthetic}<p class="synth">{SYNTHETIC_BANNER}</p>{/if}
    {#if !section}
      <p class="empty">That section is no longer in this document.</p>
    {/if}
    {#each doc.sections as s (s.chunk_id)}
      {#if s.chunk_id === chunk}
        <section class="sec is-cited" data-chunk={s.chunk_id} tabindex="-1" aria-label={s.section} aria-current="location" bind:this={cited}>
          <p class="head"><span class="st-type {typeClass(s.type)}">{TYPE_LABEL[s.type]}</span> <b>{s.section}</b></p>
          <p class="passage-body">{#each segs as g}{#if g.marked}<mark>{g.text}</mark>{:else}{g.text}{/if}{/each}</p>
        </section>
      {:else}
        <section class="sec" data-chunk={s.chunk_id} aria-label={s.section}>
          <p class="head"><span class="st-type {typeClass(s.type)}">{TYPE_LABEL[s.type]}</span> <b>{s.section}</b></p>
          <p class="section-body">{s.body}</p>
        </section>
      {/if}
    {/each}
    <p class="where">{doc.title} · {doc.vehicle === "all vehicles" ? "every vehicle" : doc.vehicle}</p>
    <div class="st-actions is-single">
      <button type="button" class="st-btn" onclick={onOpenDoc}>Document outline</button>
    </div>
  {:else}
    <p class="empty">Opening the passage…</p>
  {/if}
</div>

<style>
  .passage { display: flex; flex-direction: column; gap: var(--space-2); padding-bottom: var(--space-4); }
  .back { align-self: flex-start; background: none; border: 0; padding: 0; min-height: var(--size-touch); font: 600 12px/1.2 var(--font-sans); color: var(--link); cursor: pointer; }
  p { margin: 0; }
  .synth { align-self: flex-start; padding: 3px 8px; border-radius: var(--radius-sm); background: var(--caution-soft); color: var(--caution); font: 800 10px/1.2 var(--font-sans); letter-spacing: .06em; text-transform: uppercase; }
  .head { display: flex; align-items: center; gap: 8px; font: 400 13px/1.3 var(--font-sans); color: var(--ink); }
  .sec { display: flex; flex-direction: column; gap: 6px; scroll-margin-top: var(--space-3); }
  .sec:focus { outline: none; }
  .sec:focus-visible { outline: 2px solid var(--link); outline-offset: 2px; border-radius: var(--radius-sm); }
  .passage-body, .section-body { padding: 10px 12px; border-radius: var(--radius-sm); background: var(--surface); border: 1px solid var(--line); font: 400 15px/1.5 var(--font-sans); color: var(--ink-muted); }
  .passage-body { border-color: var(--line-strong); color: var(--ink); }
  mark { background: var(--signal); color: var(--on-signal); padding: 0 2px; border-radius: 2px; }
  .where, .empty { font: 400 11px/1.3 var(--font-sans); color: var(--ink-faint); }
</style>
