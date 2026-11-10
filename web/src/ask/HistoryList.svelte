<script lang="ts">
  // This session's questions, newest first. Each row leads with the number, so it doubles as a
  // scratchpad of torques for the job, and keeps the scope the question was asked in. A result that
  // didn't finish is its own plain row, never a number.
  import type { HistoryEntry } from "../lib/session";
  import { answerState, documentTitle, heroValue } from "./answer";

  let {
    entries,
    onOpen,
    canOpen = true,
    onOpenBoard,
  }: {
    entries: HistoryEntry[];
    /** Reopen the stored answer; no new request. */
    onOpen?: (e: HistoryEntry) => void;
    /** False while a question is in flight: a stored answer must not replace it. */
    canOpen?: boolean;
    onOpenBoard?: (postId: number) => void;
  } = $props();

  type Result = { tone: "error" | "number" | "plain"; text: string; synthetic: boolean };

  // The answer screen's own state decides the row (answerState), so the two cannot drift; only a
  // "pass" state may lead with a number, by the same single-value rule as the hero (heroValue).
  function result(e: HistoryEntry): Result {
    const r = e.response;
    const synthetic = r.sources.some((s) => s.synthetic);
    switch (answerState({ kind: "answer", question: e.question, response: r })) {
      case "error":
        return { tone: "error", text: "Didn't finish", synthetic: false };
      case "none":
      case "none_board":
        return { tone: "plain", text: "Not in docs", synthetic: false };
      case "chooser":
        return { tone: "plain", text: "Needed a choice", synthetic: false };
      case "fail":
        return { tone: "plain", text: "Unconfirmed", synthetic };
      case "quoted_hazard":
        return { tone: "plain", text: "Safety rule", synthetic };
      case "quoted_steps":
        return { tone: "plain", text: "Steps", synthetic };
      default: {
        const hero = heroValue(r);
        return hero ? { tone: "number", text: `${hero.number} ${hero.unit}`, synthetic } : { tone: "plain", text: "Answered", synthetic };
      }
    }
  }

  function job(e: HistoryEntry): string | null {
    const id = e.question.context.job;
    if (!id) return null;
    const src = e.response.sources.find((s) => s.document === id);
    return src ? documentTitle(src) : id;
  }
</script>

<div class="history" role="region" aria-label="Session history">
  {#if entries.length === 0}
    <p class="empty">No questions yet in this session.</p>
  {/if}
  {#each entries as e (e.id)}
    {@const res = result(e)}
    {@const j = job(e)}
    <div class="st-history" class:is-error={res.tone === "error"}>
      <div class="st-history-q">
        {e.question.text}
        <small>
          {e.question.context.vehicle ?? "Any vehicle"}{#if j} · {j}{/if}{#if e.sourceVehicle && e.sourceVehicle.toLowerCase() !== (e.question.context.vehicle ?? "").toLowerCase()} · Source: {e.sourceVehicle}{/if}
        </small>
        <span class="acts">
          {#if onOpen}
            <button type="button" class="link open" aria-label="Open answer: {e.question.text}" disabled={!canOpen} onclick={() => onOpen(e)}>Open answer</button>
          {/if}
          {#if e.posted}
            <button type="button" class="link" onclick={() => onOpenBoard?.(e.posted!.post_id)}>Open on board</button>
          {/if}
        </span>
      </div>
      <div class="res">
        {#if res.tone === "error"}
          <span class="st-history-a plain">{res.text}</span>
        {:else}
          <span class="st-history-a" class:plain={res.tone === "plain"}>{res.text}</span>
          {#if res.synthetic}<span class="synth">Invented test value</span>{/if}
        {/if}
      </div>
    </div>
  {/each}
</div>

<style>
  .history { display: flex; flex-direction: column; }
  .empty { margin: 0; font: 400 13px/1.4 var(--font-sans); color: var(--ink-faint); }
  .res { display: flex; flex-direction: column; align-items: flex-end; gap: 3px; }
  .st-history-a.plain { font: 700 12px/1.2 var(--font-sans); color: var(--ink-muted); }
  .st-history.is-error .st-history-q { color: var(--ink-muted); }
  .synth { font: 800 9px/1.2 var(--font-sans); letter-spacing: .06em; text-transform: uppercase; color: var(--caution); white-space: nowrap; }
  .acts { display: flex; flex-wrap: wrap; gap: var(--space-3); margin-top: 4px; }
  .link:disabled { color: var(--ink-faint); cursor: default; }
  .link { display: block; background: none; border: 0; padding: 0; min-height: 28px; font: 600 11px/1.2 var(--font-sans); color: var(--link); cursor: pointer; }
</style>
