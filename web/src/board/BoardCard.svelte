<script lang="ts">
  // One feed card. Every card has the same layout: the question, who and when, then fixed-size
  // labels for severity and (when it matters) status, and the answer count as an italic footer. A tip
  // carries a neutral Tip label and, in place of severity, a neutral Not rated label in the same
  // fixed size: tips are unrated, so no risk judgement is shown that nobody made.
  import type { Post } from "../lib/types";
  import { SEVERITY, ago, answersLine, severityClass } from "./board";

  let { post, now, onOpen }: { post: Post; now: number; onOpen: (id: number, tip: boolean) => void } = $props();
</script>

<button type="button" class="st-card" onclick={() => onOpen(post.id, post.kind === "tip")}>
  <span class="st-card-q st-user-text">{post.question}</span>
  <span class="st-card-meta">
    <span>{post.author.name} · {ago(post.created_at, now)}</span>
    <span class="st-card-tags">
      {#if post.kind === "tip"}
        <span class="st-tag is-tip">Tip</span>
        <span class="st-tag is-unrated">Not rated</span>
      {:else}
        <span class="st-tag {severityClass(post.severity)}">{SEVERITY[post.severity]}</span>
      {/if}
      {#if post.status === "open"}
        <span class="st-tag is-open">Open</span>
      {:else if post.status === "approved"}
        <span class="st-tag is-lead">Lead OK</span>
      {/if}
    </span>
  </span>
  {#if post.answer_count > 0}
    <span class="st-card-count">{answersLine(post.answer_count)}</span>
  {/if}
</button>

<style>
  .st-card { display: block; width: 100%; box-sizing: border-box; text-align: left; font: inherit; cursor: pointer; }
  .st-card-q, .st-card-meta, .st-card-count { display: block; }
  .st-card-meta { display: flex; }
  .st-tag.is-tip, .st-tag.is-unrated { background: var(--surface-raised); color: var(--ink-muted); }
</style>
