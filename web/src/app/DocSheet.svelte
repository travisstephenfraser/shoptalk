<script lang="ts">
  // One document: its steps from the manual, then the shop's own notes in their own block (board
  // text shows in Docs only). History shows who added or removed each note.
  import { onMount, tick } from "svelte";
  import type { Api } from "../lib/api";
  import type { DocDetail } from "../lib/types";
  import { noteByline } from "./flow";
  import { ICON } from "./icons";
  import Sheet from "./Sheet.svelte";

  let { api, doc, chunk = null, back = "← Docs", onHistory, onBack }: {
    api: Pick<Api, "doc">;
    doc: string;
    /** A passage to show first (from an answer's source link). */
    chunk?: string | null;
    back?: string;
    onHistory: () => void;
    onBack: () => void;
  } = $props();

  let detail = $state<DocDetail | null>(null);
  let failed = $state(false);
  onMount(async () => {
    try {
      detail = await api.doc(doc);
      await tick();
      if (chunk) document.getElementById(`sec-${chunk}`)?.scrollIntoView({ block: "center" });
    } catch {
      failed = true;
    }
  });
  const nice = (v: string) => (v.toLowerCase() === "all vehicles" ? "All vehicles" : v);
</script>

<Sheet label={detail?.title ?? "Document"} {back} {onBack}>
  {#snippet right()}
    <button type="button" class="hist-btn" onclick={onHistory}>{@html ICON.history}History</button>
  {/snippet}
  {#if failed}
    <p class="detail">Couldn't open this document.</p>
  {:else if detail}
    <span class="eyebrow">{nice(detail.vehicle)}, {detail.system}</span>
    <h2 class="stitle">{detail.title}</h2>
    {#if detail.synthetic}<span class="synth">Invented test values</span>{/if}
    <div class="manual">
      <h3>Steps</h3>
      <ol class="sections">
        {#each detail.sections as sec (sec.chunk_id)}
          <li id="sec-{sec.chunk_id}" class:hazard={sec.type === "hazard"} class:picked={sec.chunk_id === chunk}>
            <b>{sec.section}</b> {sec.body}
          </li>
        {/each}
      </ol>
    </div>
    <div class="manual">
      <h3>Shop notes</h3>
      {#if detail.notes.length}
        <ul>
          {#each detail.notes as n (n.note_id)}
            <li class="st-user-text">{n.text}<small>{noteByline(n)}</small></li>
          {/each}
        </ul>
      {:else}
        <p class="detail">No shop notes yet.</p>
      {/if}
    </div>
  {/if}
</Sheet>

<style>
  .hist-btn { display: inline-flex; align-items: center; gap: 6px; min-height: 36px; padding: 0 12px; border-radius: 999px; border: 1px solid var(--line-strong); background: var(--surface); font: 700 12px/1 var(--font-sans); color: var(--ink); cursor: pointer; }
  .eyebrow { font: 800 10px/1.2 var(--font-sans); letter-spacing: .1em; text-transform: uppercase; color: var(--ink-muted); }
  .stitle { margin: 0; font: 800 26px/1.2 var(--font-sans); letter-spacing: -0.02em; color: var(--ink); text-wrap: balance; }
  .synth { align-self: flex-start; font: 800 9px/1.2 var(--font-sans); letter-spacing: .06em; text-transform: uppercase; color: var(--caution); }
  .detail { margin: 0; font: 400 13px/1.45 var(--font-sans); color: var(--ink-muted); }
  .manual { display: flex; flex-direction: column; gap: 8px; }
  h3 { margin: 0; font: 800 10px/1.2 var(--font-sans); letter-spacing: .1em; text-transform: uppercase; color: var(--ink-faint); }
  ol, ul { margin: 0; padding-left: 20px; display: flex; flex-direction: column; gap: 8px; font: 400 14px/1.45 var(--font-sans); color: var(--ink); }
  li b { display: block; font-weight: 700; }
  /* Each section title carries its own step number. */
  .sections { list-style: none; padding-left: 0; gap: 12px; }
  li.hazard { color: var(--caution); }
  li.picked { outline: 2px solid var(--signal); outline-offset: 4px; border-radius: 4px; }
  li small { display: block; margin-top: 2px; font: 400 11px/1.3 var(--font-sans); color: var(--ink-faint); }
</style>
