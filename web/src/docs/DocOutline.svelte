<script lang="ts">
  // A document's outline: every section with its label, the synthetic banner, the board notes in a
  // block of their own, and two equal actions. In team mode, signed in, a shop document also offers
  // Record a tip for this job, on its own row under them.
  import { onMount } from "svelte";
  import type { Api } from "../lib/api";
  import type { DocDetail } from "../lib/types";
  import TooLoud from "../ask/TooLoud.svelte";
  import { roleName } from "../board/board";
  import { SYNTHETIC_BANNER, TYPE_LABEL, plural, typeClass } from "./docs";

  let {
    api,
    docId,
    onBack,
    onOpenSection,
    onAsk,
    onPost,
    onTip,
  }: {
    api: Pick<Api, "doc">;
    docId: string;
    onBack: (system: string | null) => void;
    onOpenSection: (chunk: string) => void;
    onAsk: (d: DocDetail) => void;
    onPost: (d: DocDetail) => void;
    /** Absent: no Record a tip (session mode, or nobody signed in). */
    onTip?: (d: DocDetail) => void;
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

  const count = (d: DocDetail, t: string) => d.sections.filter((s) => s.type === t).length;
  const summary = $derived(
    doc ? [plural(count(doc, "step"), "step"), plural(count(doc, "hazard"), "hazard"), `${count(doc, "train")} background`].join(", ") : "",
  );
</script>

<div class="outline">
  <button type="button" class="back" onclick={() => onBack(doc?.system ?? null)}>‹ {doc ? doc.system : "Docs"}</button>
  {#if failed}
    <TooLoud tone="outage" title="Couldn't open that document." body="Check that ShopTalk is running, then try again." onRetry={load} />
  {:else if doc}
    <h2>{doc.title}</h2>
    <p class="scope">{doc.vehicle === "all vehicles" ? "Every vehicle" : doc.vehicle}, {doc.system}</p>
    {#if doc.synthetic}<p class="synth">{SYNTHETIC_BANNER}</p>{/if}
    <p class="counts">{summary}</p>
    <div class="toc">
      {#each doc.sections as s (s.chunk_id)}
        <button type="button" class="row" onclick={() => onOpenSection(s.chunk_id)}>
          <span class="st-type {typeClass(s.type)}">{TYPE_LABEL[s.type]}</span>
          <span class="name">{s.section}</span>
        </button>
      {/each}
    </div>
    {#if doc.notes.length}
      <section class="board-block" aria-label="Added from the board">
        <h3 class="lbl">Added from the board</h3>
        <span class="st-status is-board">Simulated roles</span>
        {#each doc.notes as n (n.note_id)}
          <div class="note">
            <p class="text st-user-text">{n.text}</p>
            <p class="prov">
              Answer by {n.author.name} ({roleName(n.author.role)}), approved by {n.approver.name} ({roleName(n.approver.role)}), added by {n.publisher.name} on {n.published_at.slice(0, 10)}
            </p>
          </div>
        {/each}
        <p class="prov">Not part of the document. Ask never uses it.</p>
      </section>
    {/if}
    <div class="st-actions">
      <button type="button" class="st-btn is-primary" onclick={() => doc && onAsk(doc)}>Ask about this</button>
      <button type="button" class="st-btn" onclick={() => doc && onPost(doc)}>Post to board</button>
    </div>
    {#if onTip && doc.synthetic}
      <div class="st-actions is-single tip">
        <button type="button" class="st-btn" onclick={() => doc && onTip?.(doc)}>Record a tip for this job</button>
      </div>
    {/if}
  {:else}
    <p class="empty">Opening the document…</p>
  {/if}
</div>

<style>
  .outline { display: flex; flex-direction: column; gap: var(--space-2); padding-bottom: var(--space-4); }
  .back { align-self: flex-start; background: none; border: 0; padding: 0; min-height: var(--size-touch); font: 600 12px/1.2 var(--font-sans); color: var(--link); cursor: pointer; }
  h2 { margin: 0; font: 800 18px/1.2 var(--font-sans); color: var(--ink); }
  p { margin: 0; }
  .scope, .counts, .empty { font: 400 11px/1.3 var(--font-sans); color: var(--ink-faint); }
  .synth { align-self: flex-start; padding: 3px 8px; border-radius: var(--radius-sm); background: var(--caution-soft); color: var(--caution); font: 800 10px/1.2 var(--font-sans); letter-spacing: .06em; text-transform: uppercase; }
  .toc { display: flex; flex-direction: column; }
  .row { display: flex; align-items: center; gap: 10px; min-height: var(--size-touch); padding: 8px 0; background: none; border: 0; border-bottom: 1px solid var(--line); text-align: left; font: 400 13px/1.3 var(--font-sans); color: var(--ink); cursor: pointer; }
  .row .st-type { flex: none; }
  .board-block { display: flex; flex-direction: column; gap: 6px; margin-top: var(--space-3); padding: 10px; border-radius: var(--radius-sm); background: var(--surface-sunk); border: 1px dashed var(--line-strong); }
  .board-block .st-status { align-self: flex-start; }
  .lbl { margin: 0; font: 800 10px/1.2 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; color: var(--ink-faint); }
  .note { display: flex; flex-direction: column; gap: 3px; }
  .note .text { font: 400 12px/1.4 var(--font-sans); color: var(--ink-muted); white-space: pre-wrap; }
  .prov { font: 400 10px/1.4 var(--font-sans); color: var(--ink-faint); }
  .st-actions { margin-top: var(--space-3); }
  .st-actions.tip { margin-top: 0; }
</style>
