<script lang="ts">
  // This session's questions, newest first. Each row leads with the number, so it doubles as a
  // scratchpad of torques for the job, and keeps the scope the question was asked in. A result that
  // didn't finish is its own plain row, never a number.
  import type { HistoryEntry } from "../lib/session";
  import { documentTitle, heroValue } from "./answer";

  let { entries, onOpenBoard }: { entries: HistoryEntry[]; onOpenBoard?: (postId: number) => void } = $props();

  function firstValue(answer: string): { number: string; unit: string } | null {
    const m = /(\d+(?:[.,]\d+)*(?:\s?(?:-|–|to)\s?\d+(?:[.,]\d+)*)?)\s?([A-Za-z°%µ][A-Za-z0-9°%µ·/-]*)/.exec(answer);
    return m ? { number: m[1], unit: m[2].replace(/[.,]$/, "") } : null;
  }

  type Result = { tone: "error" | "number" | "plain"; text: string; synthetic: boolean };

  function result(e: HistoryEntry): Result {
    const r = e.response;
    if (r.verdict === "ERROR" || r.cancelled) return { tone: "error", text: "Didn't finish", synthetic: false };
    const synthetic = r.sources.some((s) => s.synthetic);
    // The answer's lead value, or the first number with a unit anywhere in it.
    const hero = heroValue(r.answer) ?? firstValue(r.answer);
    if (hero) return { tone: "number", text: `${hero.number} ${hero.unit}`, synthetic };
    if (r.verdict === "NONE") return { tone: "plain", text: "Not in documents", synthetic: false };
    if (r.verdict === "FAIL") return { tone: "plain", text: "Unconfirmed", synthetic };
    if (r.verdict === "QUOTED") return { tone: "plain", text: r.type === "hazard" ? "Safety rule" : "Steps", synthetic };
    return { tone: "plain", text: "Answered", synthetic };
  }

  function job(e: HistoryEntry): string | null {
    const id = e.question.context.job;
    if (!id) return null;
    const src = e.response.sources.find((s) => s.document === id);
    return src ? documentTitle(src) : id;
  }
</script>

<div class="history" aria-label="Session history">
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
        {#if e.posted}
          <button type="button" class="link" onclick={() => onOpenBoard?.(e.posted!.post_id)}>Open on board</button>
        {/if}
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
  .link { display: block; margin-top: 4px; background: none; border: 0; padding: 0; min-height: 28px; font: 600 11px/1.2 var(--font-sans); color: var(--link); cursor: pointer; }
</style>
