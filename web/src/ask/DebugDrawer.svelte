<script lang="ts">
  // The team's debug drawer (long-press the wordmark): the trust numbers behind the last answer.
  // A cost the backend could not price reads "unknown", never $0.
  import type { AskResponse } from "../lib/types";

  import { onMount } from "svelte";

  let { response, onClose }: { response: AskResponse | null; onClose: () => void } = $props();

  let drawer: HTMLElement;
  onMount(() => drawer.focus()); // focus moves in; the shell returns it to the wordmark on close

  // Focus trap: Tab and Shift+Tab cycle through the drawer's own controls and never leave it.
  const FOCUSABLE = 'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
  function onKey(e: KeyboardEvent) {
    if (e.key === "Escape") return onClose();
    if (e.key !== "Tab") return;
    const items = [...drawer.querySelectorAll<HTMLElement>(FOCUSABLE)];
    const active = document.activeElement;
    const inside = active instanceof HTMLElement && drawer.contains(active) && active !== drawer;
    if (items.length === 0) {
      e.preventDefault();
      drawer.focus();
      return;
    }
    const first = items[0];
    const last = items[items.length - 1];
    if (e.shiftKey ? !inside || active === first : !inside || active === last) {
      e.preventDefault();
      (e.shiftKey ? last : first).focus();
    }
  }

  const debug = $derived(response?.debug ?? null);
  const usd = (n: number | null) => (n === null ? "unknown" : `$${n.toFixed(4)}`);
  const ms = (n: number) => `${n.toFixed(1)} ms`;
  const pct = (p: number) => p.toFixed(2);
</script>

<svelte:window onkeydown={onKey} />
<div class="scrim" role="presentation"></div>
<div class="drawer" bind:this={drawer} tabindex="-1" role="dialog" aria-label="Debug" aria-modal="true">
  <header>
    <b>Debug <span>(team only)</span></b>
    <button type="button" class="st-btn" onclick={onClose}>Close</button>
  </header>
  {#if !response}
    <p class="none">No answer yet in this session.</p>
  {:else}
    <p class="line"><span class="k">Heard</span> {response.heard}</p>
    <p class="line"><span class="k">Verdict</span> {response.verdict}{#if response.cancelled} (cancelled){/if}</p>
    <p class="line"><span class="k">Severity</span> {response.severity ?? "none"}</p>
    {#if !debug}
      <p class="none">No debug data came with this answer.</p>
    {:else}
      <p class="line"><span class="k">Pick</span> {debug.pick ?? "none"}</p>
      <p class="line"><span class="k">Shortlist size</span> {debug.shortlist_size}</p>
      {#if debug.reasons.length}
        <h3>Reasons</h3>
        <div class="st-readout">{#each debug.reasons as r}<div class="row">{r}</div>{/each}</div>
      {/if}
      <h3>Probabilities</h3>
      <div class="st-readout">
        {#each Object.entries(debug.probabilities) as [question, options] (question)}
          <div class="row"><span class="k">{question}</span></div>
          {#each Object.entries(options) as [option, p] (option)}
            <div class="row">  {option} <span class="v">{pct(p)}</span></div>
          {/each}
        {/each}
      </div>
      <h3>Stage timings</h3>
      <div class="st-readout">
        {#each Object.entries(debug.timings_ms) as [stage, t] (stage)}
          <div class="row timing"><span class="k">{stage}</span> <span class="v">{ms(t)}</span></div>
        {/each}
      </div>
      <h3>Cost</h3>
      <div class="st-readout">
        <!-- Unkeyed: the pipeline emits one generate row per attempt, so a retry repeats a stage. -->
        {#each debug.costs as c}
          <div class="row cost"><span class="k">{c.stage}</span> <span class="v">{usd(c.cost_usd)}</span></div>
        {/each}
        <div class="row cost"><span class="k">total</span> <span class="v">{usd(debug.total_cost_usd)}</span></div>
      </div>
      <h3>Hashes</h3>
      <div class="st-readout">
        <div class="row"><span class="k">prompt</span> {debug.prompt_hash}</div>
        <div class="row"><span class="k">config</span> {debug.config_hash}</div>
        <div class="row"><span class="k">corpus</span> {debug.corpus_hash}</div>
      </div>
    {/if}
  {/if}
</div>

<style>
  .scrim { position: fixed; inset: 0; background: rgb(0 0 0 / .45); z-index: 20; }
  .drawer { position: fixed; left: 0; right: 0; bottom: 0; z-index: 21; max-width: 480px; margin: 0 auto; max-height: 80dvh; overflow-y: auto; box-sizing: border-box; padding: var(--space-3) var(--space-4) var(--space-4); border-radius: var(--radius-lg) var(--radius-lg) 0 0; background: var(--surface); border-top: 1px solid var(--line-strong); display: flex; flex-direction: column; gap: var(--space-2); }
  header { display: flex; justify-content: space-between; align-items: center; gap: var(--space-2); }
  header b { font: 800 13px/1.2 var(--font-sans); color: var(--ink); }
  header b span { font-weight: 500; color: var(--ink-faint); font-size: 11px; }
  header .st-btn { width: 96px; }
  h3 { margin: var(--space-2) 0 0; font: 800 10px/1.2 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; color: var(--ink-faint); }
  .line, .none { margin: 0; font: 400 12px/1.4 var(--font-sans); color: var(--ink); word-break: break-word; }
  .line .k { display: inline-block; min-width: 92px; color: var(--ink-faint); font-weight: 700; }
  .none { color: var(--ink-faint); }
  .st-readout { white-space: normal; }
  .row { white-space: pre; overflow-x: auto; overflow-y: hidden; }
</style>
