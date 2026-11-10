<script lang="ts">
  // A lead adds the approved answer as a labelled note at the end of one of the shop's own synthetic
  // documents. Only documents that fit the post's vehicle, system and job are offered, and the lead
  // must confirm the note's scope before it is sent. Ask never searches notes.
  import { onDestroy, onMount, tick, untrack } from "svelte";
  import { ApiError, type Api } from "../lib/api";
  import type { Answer, DocSummary, Note, Post } from "../lib/types";
  import TooLoud from "../ask/TooLoud.svelte";
  import { BUSY, docTitle, noteTargets } from "./board";

  let {
    api,
    post,
    answer,
    docs,
    onDone,
    onCancel,
    onSignedOut,
  }: {
    api: Pick<Api, "addNote">;
    post: Post;
    answer: Answer;
    docs: DocSummary[];
    onDone: (note: Note) => void;
    onCancel: () => void;
    /** A 401: this device's person is no longer valid. */
    onSignedOut?: () => void;
  } = $props();

  // Modal focus: in on open, trapped while open, back to the opener on close.
  let dialog: HTMLDivElement;
  let heading: HTMLHeadingElement;
  const opener = untrack(() => (document.activeElement instanceof HTMLElement ? document.activeElement : null));
  onMount(() => {
    void tick().then(() => heading?.focus());
  });
  onDestroy(() => {
    if (opener?.isConnected) opener.focus();
  });
  function focusables(): HTMLElement[] {
    return [...dialog.querySelectorAll<HTMLElement>("input:not([disabled]), button:not([disabled])")];
  }
  function onKey(e: KeyboardEvent) {
    if (e.key === "Escape") {
      e.preventDefault();
      onCancel();
      return;
    }
    if (e.key !== "Tab") return;
    const list = focusables();
    if (list.length === 0) return;
    const first = list[0];
    const last = list[list.length - 1];
    const at = document.activeElement;
    if (e.shiftKey && (at === first || at === heading || !dialog.contains(at))) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && (at === last || !dialog.contains(at))) {
      e.preventDefault();
      first.focus();
    }
  }

  const targets = $derived(noteTargets(post, docs));
  let target = $state<string | null>(untrack(() => (noteTargets(post, docs).length === 1 ? noteTargets(post, docs)[0].doc : null)));
  let confirmed = $state(false);
  let sending = $state(false);
  let problem = $state<string | null>(null);

  const chosen = $derived(targets.find((d) => d.doc === target) ?? null);
  const job = $derived(post.job ?? null);

  function pick(doc: string) {
    if (doc !== target) confirmed = false; // a new target is a new scope to confirm
    target = doc;
  }

  async function add() {
    if (!chosen || !confirmed || sending) return;
    sending = true;
    problem = null;
    try {
      const note = await api.addNote(answer.id, {
        target_doc: chosen.doc,
        confirmed_scope: { vehicle: chosen.vehicle, system: chosen.system, job },
      });
      onDone(note);
    } catch (e) {
      if (e instanceof ApiError && e.code === "busy") problem = BUSY;
      else if (e instanceof ApiError && e.status === 401) onSignedOut?.();
      else if (e instanceof ApiError && e.status === 403) problem = "Only a lead can add a note.";
      else if (e instanceof ApiError && e.status === 422) problem = "That document doesn't fit this post's scope.";
      else problem = "Couldn't add the note. Try again.";
    } finally {
      sending = false;
    }
  }
</script>

<div class="scrim">
  <div class="dialog" role="dialog" aria-modal="true" aria-label="Add note to document" tabindex="-1" bind:this={dialog} onkeydown={onKey}>
    <span class="st-status is-board sim">Simulated roles</span>
    <h2 tabindex="-1" bind:this={heading}>Add note to document</h2>
    <p class="sub">The approved answer goes at the end of the document in Docs, labelled "Added from the board". Ask never uses it.</p>

    {#if targets.length === 0}
      <p class="sub">No shop document fits this post's vehicle, system and job.</p>
    {:else}
      <fieldset>
        <legend>Document</legend>
        {#each targets as d (d.doc)}
          <label class="target">
            <input type="radio" name="note-target" value={d.doc} checked={target === d.doc} onchange={() => pick(d.doc)} />
            <span>{d.title}<small>{d.vehicle} · {d.system}</small></span>
          </label>
        {/each}
      </fieldset>
    {/if}

    {#if chosen}
      <dl class="scope">
        <div><dt>Vehicle</dt><dd>{chosen.vehicle}</dd></div>
        <div><dt>System</dt><dd>{chosen.system}</dd></div>
        <div><dt>Job</dt><dd>{job ? docTitle(docs, job) : "No job"}</dd></div>
      </dl>
      <label class="confirm">
        <input type="checkbox" bind:checked={confirmed} />
        <span>I confirm this vehicle, system and job</span>
      </label>
    {/if}

    {#if problem}
      <TooLoud tone="plain" title={problem} body="" />
    {/if}

    <div class="st-actions">
      <button type="button" class="st-btn" onclick={onCancel}>Cancel</button>
      <button type="button" class="st-btn is-primary" disabled={!chosen || !confirmed || sending} onclick={add}>Add note</button>
    </div>
  </div>
</div>

<style>
  .scrim { position: fixed; inset: 0; z-index: 10; display: flex; align-items: flex-end; justify-content: center; background: rgba(0, 0, 0, .6); }
  .dialog { display: flex; flex-direction: column; gap: var(--space-3); width: 100%; max-width: 480px; max-height: 90dvh; overflow-y: auto; box-sizing: border-box; padding: var(--space-4); background: var(--surface); border: 1px solid var(--line-strong); border-radius: var(--radius-lg) var(--radius-lg) 0 0; }
  .sim { align-self: flex-start; }
  h2 { margin: 0; font: 700 16px/1.3 var(--font-sans); color: var(--ink); }
  h2:focus { outline: none; }
  .sub { margin: 0; font: 400 12px/1.4 var(--font-sans); color: var(--ink-muted); }
  fieldset { margin: 0; padding: 0; border: 0; display: flex; flex-direction: column; gap: 6px; }
  legend { margin-bottom: 4px; font: 800 10px/1.2 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; color: var(--ink-faint); }
  .target { display: flex; gap: var(--space-2); align-items: center; min-height: var(--size-touch); padding: 0 10px; border-radius: var(--radius-md); background: var(--surface-raised); border: 1px solid var(--line); font: 400 12px/1.3 var(--font-sans); color: var(--ink); cursor: pointer; }
  .target small { display: block; font-size: 10px; color: var(--ink-faint); }
  .scope { margin: 0; display: flex; flex-direction: column; gap: 4px; padding: 9px 11px; border-radius: var(--radius-sm); background: var(--surface-sunk); border: 1px solid var(--line); }
  .scope div { display: flex; justify-content: space-between; gap: var(--space-2); font: 400 12px/1.3 var(--font-sans); }
  .scope dt { color: var(--ink-faint); }
  .scope dd { margin: 0; color: var(--ink); font-weight: 700; text-align: right; }
  .confirm { display: flex; gap: var(--space-2); align-items: center; min-height: var(--size-touch); font: 600 12px/1.3 var(--font-sans); color: var(--ink); cursor: pointer; }
</style>
