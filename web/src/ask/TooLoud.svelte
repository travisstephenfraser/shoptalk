<script lang="ts">
  // The voice-stage prompt: "It's loud in here." by default, reused for the other reasons a recording
  // produced no question (off-script line, blocked mic, voice unavailable). It never switches modes:
  // typing happens only when the worker taps "Type it instead".
  let {
    title = "It's loud in here.",
    body = "The mic picked up more noise than speech.",
    tone = "loud",
    onType,
    onRetry,
  }: {
    title?: string;
    body?: string;
    /** loud: orange, the too-loud prompt; outage: red, the service is down; plain: neither. */
    tone?: "loud" | "outage" | "plain";
    onType?: () => void;
    onRetry?: () => void;
  } = $props();
</script>

<div class="voice-problem is-{tone}" role="status">
  <p><b>{title}</b> {body}</p>
  {#if onType || onRetry}
  <div class="st-actions" class:is-single={!onType || !onRetry}>
    {#if onType}
      <button type="button" class="st-btn {tone === 'loud' ? 'is-warn' : 'is-primary'}" onclick={() => onType?.()}>Type it instead</button>
    {/if}
    {#if onRetry}
      <button type="button" class="st-btn" onclick={() => onRetry?.()}>Try again</button>
    {/if}
  </div>
  {/if}
</div>

<style>
  .voice-problem { display: flex; flex-direction: column; gap: var(--space-2); padding: 10px 12px; border-radius: var(--radius-md); background: var(--surface); border: 1px solid var(--line-strong); font: 400 13px/1.4 var(--font-sans); color: var(--ink); }
  .voice-problem p { margin: 0; }
  .is-loud { background: var(--caution-soft); border-color: var(--caution-fill); }
  .is-loud b { color: var(--caution); }
  .is-outage { background: var(--danger-soft); border-color: var(--danger); }
  .is-outage b { color: var(--danger); }
</style>
