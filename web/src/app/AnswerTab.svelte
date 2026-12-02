<script lang="ts">
  // Answer: everyone can help. Open questions from coworkers, newest first, each with one Answer
  // button that opens the compose sheet.
  import type { Post } from "../lib/types";
  import { clock } from "./flow";
  import { ICON } from "./icons";

  let {
    posts,
    meId,
    helped = null,
    onCompose,
    onShareTip,
  }: {
    posts: Post[];
    meId: string | null;
    /** How many answers this person gave this week, when known. */
    helped?: number | null;
    onCompose: (post: Post) => void;
    /** Share a tip before anyone asks; left out in a scripted session, where tips aren't taken. */
    onShareTip?: () => void;
  } = $props();

  const open = $derived(
    posts
      .filter((p) => p.kind === "question" && p.status === "open" && p.author.id !== meId)
      .sort((a, b) => b.created_at.localeCompare(a.created_at)),
  );
</script>

<div class="page">
  <h2 class="ptitle">Help your shop</h2>
  <p class="pnote">Unanswered questions from your coworkers.</p>
  {#if onShareTip}
    <button type="button" class="tip" onclick={onShareTip}>
      <span class="tip-ic">{@html ICON.pencil}</span>
      <span><b>Share a tip</b>Know something the manuals don't say? Pass it on.</span>
    </button>
  {/if}
  {#if open.length === 0}
    <div class="empty"><div class="ring">{@html ICON.check}</div><b>Nothing waiting</b>Every open question has an answer. Nice work.</div>
  {/if}
  {#each open as p (p.id)}
    <div class="ask-card">
      <div class="meta"><span><b>{p.author.name}</b> asked</span><span>{clock(p.created_at)}</span></div>
      <div class="q st-user-text">{p.question}</div>
      <button type="button" class="btn ok" onclick={() => onCompose(p)}>{@html ICON.mic}Answer</button>
    </div>
  {/each}
  {#if helped !== null && helped > 0}
    <p class="helped">You've helped {helped} {helped === 1 ? "time" : "times"} this week.</p>
  {/if}
</div>

<style>
  .tip { display: flex; align-items: center; gap: 12px; width: 100%; padding: 12px 14px; border-radius: 14px; border: 1px dashed var(--ok); background: transparent; color: var(--ink); text-align: left; cursor: pointer; }
  .tip b { display: block; font: 700 15px/1.3 var(--font-sans); color: var(--ok); }
  .tip > span:last-child { font: 400 13px/1.4 var(--font-sans); color: var(--ink-muted); }
  .tip-ic { flex: none; width: 36px; height: 36px; border-radius: 50%; display: grid; place-items: center; background: var(--ok-soft); color: var(--ok); }
  .tip-ic :global(svg) { width: 16px; height: 16px; }
  .page { display: flex; flex-direction: column; gap: 10px; padding: 6px 16px 16px; }
  .ptitle { margin: 4px 0 0; font: 800 28px/1.15 var(--font-sans); letter-spacing: -0.025em; color: var(--ink); text-wrap: balance; }
  .pnote { margin: 0 0 6px; font: 400 14px/1.45 var(--font-sans); color: var(--ink-muted); }
  .ask-card { display: flex; flex-direction: column; gap: 10px; padding: 14px; border-radius: 14px; background: var(--surface); border: 1px solid var(--line); }
  .meta { display: flex; justify-content: space-between; font: 400 12px/1.3 var(--font-sans); color: var(--ink-faint); }
  .meta b { color: var(--ink-muted); font-weight: 600; }
  .q { font: 600 16px/1.35 var(--font-sans); color: var(--ink); }
  .btn { display: flex; align-items: center; justify-content: center; gap: 8px; min-height: 50px; padding: 0 16px; border-radius: 12px; border: 0; font: 700 14px/1 var(--font-sans); width: 100%; cursor: pointer; }
  .btn.ok { background: var(--ok); color: #0f2216; }
  .empty { display: flex; flex-direction: column; align-items: center; gap: 8px; text-align: center; padding: 40px 20px; font: 400 14px/1.45 var(--font-sans); color: var(--ink-muted); }
  .empty b { color: var(--ink); font-size: 16px; }
  .ring { width: 56px; height: 56px; border-radius: 50%; background: var(--ok-soft); color: var(--ok); display: grid; place-items: center; margin-bottom: 4px; }
  .helped { margin: 0; padding-top: 6px; text-align: center; font: 400 12px/1.4 var(--font-sans); color: #a8e8bc; }
</style>
