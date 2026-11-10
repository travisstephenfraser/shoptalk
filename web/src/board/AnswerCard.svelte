<script lang="ts">
  // One board answer: a coworker's note, never document guidance. Plain card; only the lead-approved
  // answer gets the yellow outline. No stripes, no hero number.
  import type { Answer, DocSummary, Note } from "../lib/types";
  import { ago, docTitle, roleName } from "./board";

  let {
    answer,
    lead,
    notes,
    docs,
    now,
    busy = false,
    onVote,
    onApprove,
    onAddNote,
    onRemoveNote,
  }: {
    answer: Answer;
    /** The viewer is a lead (role-play): Approve, Add note and Remove note show. */
    lead: boolean;
    notes: Note[];
    docs: DocSummary[];
    now: number;
    busy?: boolean;
    onVote: (a: Answer) => void;
    onApprove: (a: Answer) => void;
    onAddNote: (a: Answer) => void;
    onRemoveNote: (n: Note) => void;
  } = $props();

  const second = $derived(lead ? (answer.approved ? "note" : "approve") : null);
</script>

<article class="st-answer" class:is-lead={answer.approved}>
  <div class="st-answer-who">
    <b>{answer.author.name} · {roleName(answer.author.role)}</b>
    {#if answer.approved}
      <span class="st-tag is-lead">Lead OK</span>
    {:else}
      <span>{ago(answer.created_at, now)}</span>
    {/if}
  </div>
  <p class="text st-user-text">{answer.text}</p>
  <div class="st-actions" class:is-single={second === null}>
    <button type="button" class="st-btn" disabled={busy} onclick={() => onVote(answer)}>Helpful · {answer.votes}</button>
    {#if second === "approve"}
      <button type="button" class="st-btn" disabled={busy} onclick={() => onApprove(answer)}>Approve</button>
    {:else if second === "note"}
      <button type="button" class="st-btn is-primary" disabled={busy} onclick={() => onAddNote(answer)}>Add note to document</button>
    {/if}
  </div>
  {#each notes as note (note.note_id)}
    <div class="note">
      <span class="st-status is-board">Simulated roles</span>
      <p>Added to <b>{docTitle(docs, note.target_doc)}</b> in Docs. Ask never uses it.</p>
      <p class="prov">Added from the board by {note.publisher.name}, {note.published_at.slice(0, 10)} · answer by {note.author.name}, approved by {note.approver.name}</p>
      {#if lead}
        <div class="st-actions is-single">
          <button type="button" class="st-btn" disabled={busy} onclick={() => onRemoveNote(note)}>Remove note</button>
        </div>
      {/if}
    </div>
  {/each}
</article>

<style>
  .text { margin: 0; white-space: pre-wrap; }
  .note { display: flex; flex-direction: column; gap: 6px; margin-top: var(--space-2); padding: 8px 10px; border-radius: var(--radius-sm); background: var(--surface-sunk); border: 1px solid var(--line); }
  .note .st-status { align-self: flex-start; }
  .note p { margin: 0; font: 400 11px/1.4 var(--font-sans); color: var(--ink-muted); }
  .note b { color: var(--ink); }
  .note .prov { font-size: 10px; color: var(--ink-faint); }
</style>
