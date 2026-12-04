<script lang="ts">
  // A full-screen sheet over the app, as in the prototype: a back link (and an optional control on
  // the right), a scrolling body and an optional footer. Escape goes back.
  import { onMount, type Snippet } from "svelte";

  let {
    label,
    back = "← Back",
    onBack,
    right,
    children,
    foot,
  }: {
    label: string;
    back?: string;
    onBack: () => void;
    right?: Snippet;
    children: Snippet;
    foot?: Snippet;
  } = $props();

  let backBtn = $state<HTMLButtonElement | undefined>();
  onMount(() => backBtn?.focus({ preventScroll: true }));
</script>

<div
  class="sheet"
  role="dialog"
  aria-label={label}
  tabindex="-1"
  onkeydown={(e) => {
    if (e.key === "Escape") {
      e.stopPropagation();
      onBack();
    }
  }}
>
  <div class="shead">
    <button type="button" class="back" bind:this={backBtn} onclick={onBack}>{back}</button>
    {#if right}{@render right()}{/if}
  </div>
  <div class="sbody">{@render children()}</div>
  {#if foot}<div class="sfoot">{@render foot()}</div>{/if}
</div>

<style>
  .sheet { position: absolute; inset: 0; z-index: 5; background: var(--ground); display: flex; flex-direction: column; animation: up .22s ease-out; }
  .shead { display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 22px 20px 8px; flex: none; }
  .back { background: none; border: 0; min-height: 40px; padding: 0; font: 700 14px/1 var(--font-sans); color: var(--signal); cursor: pointer; }
  .sbody { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 14px; padding: 6px 20px 16px; min-height: 0; }
  .sbody > :global(*) { flex-shrink: 0; }
  .sfoot { flex: none; display: flex; flex-direction: column; gap: 8px; padding: 0 20px 22px; }
  @keyframes up { from { transform: translateY(24px); opacity: 0; } to { transform: none; opacity: 1; } }
  @media (prefers-reduced-motion: reduce) { .sheet { animation: none; } }
</style>
