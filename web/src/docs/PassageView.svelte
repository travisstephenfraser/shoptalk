<script lang="ts">
  // One section in full. When it was opened from an answer, the cited span is marked, found through
  // the offset and verified against the quoted text first; an unverifiable span is not marked.
  import { onMount } from "svelte";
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

  async function load() {
    failed = false;
    try {
      doc = await api.doc(docId);
    } catch {
      failed = true;
    }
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
    {#if section}
      <p class="head"><span class="st-type {typeClass(section.type)}">{TYPE_LABEL[section.type]}</span> <b>{section.section}</b></p>
      <p class="passage-body">{#each segs as s}{#if s.marked}<mark>{s.text}</mark>{:else}{s.text}{/if}{/each}</p>
      <p class="where">{doc.title} · {doc.vehicle === "all vehicles" ? "every vehicle" : doc.vehicle}</p>
    {:else}
      <p class="empty">That section is no longer in this document.</p>
    {/if}
    <div class="st-actions is-single">
      <button type="button" class="st-btn" onclick={onOpenDoc}>Open the whole document</button>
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
  .passage-body { padding: 10px 12px; border-radius: var(--radius-sm); background: var(--surface); border: 1px solid var(--line-strong); font: 400 15px/1.5 var(--font-sans); color: var(--ink); }
  mark { background: var(--signal); color: var(--on-signal); padding: 0 2px; border-radius: 2px; }
  .where, .empty { font: 400 11px/1.3 var(--font-sans); color: var(--ink-faint); }
</style>
