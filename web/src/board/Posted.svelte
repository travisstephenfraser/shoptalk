<script lang="ts">
  // Posted: who can answer, and the severity the server set at post time. A saved tip has no
  // severity call: it says a lead checks it, and View tip opens its thread.
  import type { Post } from "../lib/types";
  import { SEVERITY, severityClass } from "./board";

  let {
    post,
    onViewBoard,
    onViewTip,
    onBackToJob,
    backToDocs = false,
  }: { post: Post; onViewBoard: () => void; onViewTip?: () => void; onBackToJob: () => void; backToDocs?: boolean } = $props();

  const tip = $derived(post.kind === "tip");
</script>

<section class="posted" aria-label={tip ? "Tip saved" : "Posted"}>
  <span class="st-status is-board sim">Simulated roles</span>
  <div class="done">
    <div class="ck" aria-hidden="true">✓</div>
    {#if tip}
      <h2>Tip saved. A lead checks it before it goes in the docs.</h2>
      <p class="q st-user-text">"{post.question}"</p>
      <p>It's on the board as your tip. Coworkers can add to it.</p>
    {:else}
      <h2>Posted to the board</h2>
      <p class="q st-user-text">"{post.question}"</p>
      <p>Anyone in the shop can answer. You'll see a number on <b>Board</b>, top right, when they do.</p>
      <p class="sev">Severity, set when it was posted: <span class="st-tag {severityClass(post.severity)}">{SEVERITY[post.severity]}</span></p>
      {#if !post.severity_classified}
        <p class="sub">ShopTalk couldn't rate this one, so it counts as high.</p>
      {/if}
      {#if post.severity === "high"}
        <p class="high">High severity: ask the simulated lead to review</p>
      {/if}
    {/if}
  </div>
  <div class="st-actions">
    {#if tip}
      <button type="button" class="st-btn" onclick={() => (onViewTip ?? onViewBoard)()}>View tip</button>
    {:else}
      <button type="button" class="st-btn" onclick={onViewBoard}>View board</button>
    {/if}
    <button type="button" class="st-btn is-primary" onclick={onBackToJob}>{backToDocs ? "Back to the doc" : "Back to Ask"}</button>
  </div>
</section>

<style>
  .posted { display: flex; flex-direction: column; gap: var(--space-4); }
  .sim { align-self: flex-start; }
  .done { display: flex; flex-direction: column; align-items: center; gap: var(--space-2); margin-top: var(--space-5); text-align: center; }
  .ck { width: 64px; height: 64px; border-radius: 50%; background: var(--signal); color: var(--on-signal); font: 800 34px/64px var(--font-sans); }
  h2 { margin: var(--space-2) 0 0; font: 700 18px/1.3 var(--font-sans); color: var(--ink); }
  p { margin: 0; font: 400 12px/1.45 var(--font-sans); color: var(--ink-muted); }
  p b { color: var(--ink); }
  .q { font: 600 13px/1.35 var(--font-sans); color: var(--ink); }
  .sev { display: flex; align-items: center; gap: var(--space-2); }
  .sub { font-size: 11px; color: var(--ink-faint); }
  .high { font-weight: 700; color: var(--caution); }
</style>
