<script lang="ts">
  // Approve (leads only): answered questions and tips as a stack of cards. Swipe right to approve,
  // left to reject, down to set aside for later; the round buttons on the card's edges do the same.
  // The pencil edits the answer before approving it. Every action shows Undo in the toast.
  import type { Api } from "../lib/api";
  import type { Answer, Post, Thread } from "../lib/types";
  import { sortAnswers } from "../board/board";
  import { approveQueue, clock } from "./flow";
  import { ICON } from "./icons";

  let {
    api,
    posts,
    stash,
    focus,
    meId,
    canEdit = true,
    onApprove,
    onReject,
    onStash,
    onEdit,
    onOpenLater,
    onUnstashAll,
  }: {
    api: Pick<Api, "post">;
    posts: Post[];
    stash: number[];
    focus: number | null;
    meId: string | null;
    /** False in a scripted session: an edit would be free text. */
    canEdit?: boolean;
    onApprove: (post: Post, answer: Answer) => Promise<boolean>;
    onReject: (post: Post, answer: Answer) => Promise<boolean>;
    onStash: (post: Post) => void;
    onEdit: (post: Post, answer: Answer) => void;
    onOpenLater: () => void;
    onUnstashAll: () => void;
  } = $props();

  const queue = $derived(approveQueue(posts, new Set(stash), focus));
  const laterCount = $derived(posts.filter((p) => p.status === "answered" && stash.includes(p.id)).length);
  const visible = $derived(queue.slice(0, 3));

  // Each visible card's thread, for the answer it shows.
  let threads = $state<Record<number, Thread>>({});
  $effect(() => {
    for (const p of visible) {
      const have = threads[p.id];
      if (have && have.answer_count === p.answer_count && have.status === p.status) continue;
      api.post(p.id).then((t) => (threads = { ...threads, [p.id]: t }), () => {});
    }
  });
  /** The answer a card asks about: the most helpful one not yet approved. */
  const answerOf = (p: Post): Answer | null => {
    const t = threads[p.id];
    return t ? (sortAnswers(t.answers)[0] ?? null) : null;
  };
  const nameOf = (person: { id: string; name: string }) => (person.id === meId ? "You" : person.name);

  // --- swipe ------------------------------------------------------------------------------------
  const T = 110;
  let card = $state<HTMLDivElement | undefined>();
  let dx = $state(0);
  let dy = $state(0);
  let dragging = $state(false);
  let flying = $state<"left" | "right" | "down" | null>(null);
  let busy = $state(false);
  let x0 = 0;
  let y0 = 0;
  let pid: number | null = null;
  const clamp = (v: number) => Math.max(0, Math.min(1, v));
  const down = $derived(dy > Math.abs(dx));

  function start(e: PointerEvent) {
    if (e.button !== 0 || busy || (e.target as HTMLElement).closest("button")) return;
    x0 = e.clientX;
    y0 = e.clientY;
    dx = 0;
    dy = 0;
    pid = e.pointerId;
    try {
      card?.setPointerCapture(pid);
    } catch {
      /* no capture */
    }
    dragging = true;
  }
  function move(e: PointerEvent) {
    if (!dragging || e.pointerId !== pid) return;
    dx = e.clientX - x0;
    dy = Math.max(0, e.clientY - y0);
  }
  function end() {
    if (!dragging) return;
    dragging = false;
    const top = visible[0];
    if (top && dy > T && dy > Math.abs(dx)) void act("down", top);
    else if (top && dx > T) void act("right", top);
    else if (top && dx < -T) void act("left", top);
    else {
      dx = 0;
      dy = 0;
    }
  }

  const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
  async function act(dir: "left" | "right" | "down", post: Post) {
    const answer = answerOf(post);
    if (busy || (dir !== "down" && !answer)) return;
    busy = true;
    flying = dir;
    await wait(260);
    let ok = true;
    if (dir === "down") onStash(post);
    else if (dir === "right") ok = await onApprove(post, answer!);
    else ok = await onReject(post, answer!);
    flying = null;
    dx = 0;
    dy = 0;
    busy = false;
    if (!ok) return; // the card springs back
  }

  const transform = $derived(
    flying === "right" ? "translateX(520px) rotate(24deg)"
    : flying === "left" ? "translateX(-520px) rotate(-24deg)"
    : flying === "down" ? "translateY(420px) scale(.9)"
    : dx || dy ? `translate(${dx}px, ${dy}px) rotate(${dx / 18}deg)` : "",
  );
  const sideOpacity = $derived(flying ? 0 : dragging ? Math.max(0, 1 - Math.max(Math.abs(dx), dy) / 70) : 1);
</script>

<div class="stack-wrap">
  <div class="headrow">
    <h2 class="ptitle">Check answers</h2>
    <span class="right">
      {#if queue.length}<span class="left">{queue.length} left</span>{/if}
      {#if laterCount}<button type="button" class="later-chip" onclick={onOpenLater}>{laterCount} for later</button>{/if}
    </span>
  </div>

  {#if queue.length === 0}
    {#if laterCount}
      <div class="empty">
        <div class="ring stash">{@html ICON.box}</div>
        <b>Nothing new right now</b>You set {laterCount} {laterCount === 1 ? "answer" : "answers"} aside for later.
        <button type="button" class="btn outline" onclick={onUnstashAll}>Check {laterCount === 1 ? "it" : "them"} now</button>
      </div>
    {:else}
      <div class="empty"><div class="ring">{@html ICON.check}</div><b>All caught up</b>Everything your team answered has been checked.</div>
    {/if}
  {:else}
    <div class="stack">
      {#each [...visible].reverse() as p, i (p.id)}
        {@const pos = visible.length - 1 - i}
        {@const a = answerOf(p)}
        {#if pos === 0}
          <div
            class="scard top"
            class:dragging
            bind:this={card}
            style:transform={transform}
            style:transition={dragging ? "none" : flying ? "transform .28s ease-in, opacity .28s ease-in" : "transform .25s ease-out"}
            style:opacity={flying ? 0 : 1}
            onpointerdown={start}
            onpointermove={move}
            onpointerup={end}
            onpointercancel={end}
            role="group"
            aria-label={p.kind === "tip" ? `Tip from ${p.author.name}` : p.question}
          >
            {@render body(p, a, true)}
            <span class="stamp save" style:opacity={down ? 0 : clamp(dx / T)}>Approve</span>
            <span class="stamp back" style:opacity={down ? 0 : clamp(-dx / T)}>Reject</span>
            <span class="stamp later" style:opacity={down ? clamp(dy / T) : 0}>Later</span>
          </div>
        {:else}
          <div class="scard" class:behind={pos === 1} class:behind2={pos === 2} aria-hidden="true">{@render body(p, a, false)}</div>
        {/if}
      {/each}
      <button type="button" class="round no side side-l" style:opacity={sideOpacity} disabled={busy || !answerOf(visible[0])} aria-label="Reject" onclick={() => act("left", visible[0])}>{@html ICON.x}<span class="lbl">Reject</span></button>
      <button type="button" class="round yes side side-r" style:opacity={sideOpacity} disabled={busy || !answerOf(visible[0])} aria-label="Approve" onclick={() => act("right", visible[0])}>{@html ICON.check}<span class="lbl">Approve</span></button>
      <button type="button" class="round later side side-b" style:opacity={sideOpacity} disabled={busy} aria-label="Save for later" onclick={() => act("down", visible[0])}>{@html ICON.box}<span class="lbl">Stash</span></button>
    </div>
  {/if}
</div>

{#snippet body(p: Post, a: Answer | null, top: boolean)}
  {#if p.kind === "tip"}
    <span class="kind tip">Tip to check</span>
    <div class="sq">Tip from {nameOf(p.author)}</div>
  {:else}
    <span class="kind">Answer to check</span>
    <div class="sq st-user-text">{p.question}</div>
  {/if}
  <div class="ans">
    <div class="ans-head">
      <b>{a ? `${nameOf(a.author)} ${p.kind === "tip" ? "said" : "answered"}` : "Loading the answer…"}</b>
      {#if top && a && canEdit}
        <button type="button" class="mini-edit" aria-label="Edit before approving" onclick={() => onEdit(p, a)}>{@html ICON.pencil}</button>
      {/if}
    </div>
    {#if a}<p class="st-user-text">{a.text}</p>{/if}
  </div>
  <p class="smeta">
    {p.kind === "tip" ? `Recorded at ${clock(p.created_at)}.` : `Asked by ${nameOf(p.author)} at ${clock(p.created_at)}.`}
    {#if p.answer_count > 1}{p.answer_count} answers; this is the most helpful.{/if}
  </p>
{/snippet}

<style>
  .stack-wrap { flex: 1; display: flex; flex-direction: column; padding: 16px 16px 14px; gap: 14px; min-height: 0; }
  .headrow { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .ptitle { margin: 0; font: 800 28px/1.15 var(--font-sans); letter-spacing: -0.025em; color: var(--ink); }
  .right { display: flex; gap: 10px; align-items: center; }
  .left { font: 400 13px/1 var(--font-sans); color: var(--ink-muted); }
  .later-chip { min-height: 32px; padding: 0 12px; border-radius: 999px; border: 1px solid #14263d; background: var(--surface); color: #6cb4ff; font: 700 12px/1 var(--font-sans); cursor: pointer; }
  .stack { position: relative; flex: none; margin: auto 20px; }
  .scard { position: absolute; inset: 0; overflow: hidden; display: flex; flex-direction: column; gap: 16px; padding: 22px; border-radius: 22px; background: var(--surface); border: 1px solid var(--line-strong); color: var(--ink); touch-action: none; user-select: none; -webkit-user-select: none; will-change: transform; }
  .scard.behind { transform: translateY(14px) scale(.95); filter: brightness(.55); pointer-events: none; }
  .scard.behind2 { transform: translateY(26px) scale(.9); filter: brightness(.3); pointer-events: none; }
  .scard.top { position: relative; min-height: 360px; cursor: grab; z-index: 2; box-shadow: 0 18px 40px rgba(0,0,0,.45); }
  .scard.dragging { cursor: grabbing; }
  .kind { font: 800 10px/1.2 var(--font-sans); letter-spacing: .1em; text-transform: uppercase; color: var(--signal); }
  .kind.tip { color: var(--ok); }
  .sq { font: 800 26px/1.2 var(--font-sans); letter-spacing: -0.015em; text-wrap: balance; }
  .ans { padding: 14px 16px; border-radius: 14px; background: var(--ground); border: 1px solid var(--line); display: flex; flex-direction: column; gap: 6px; }
  .ans-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .ans b { font: 700 12px/1.3 var(--font-sans); color: var(--ink-muted); }
  .ans p { margin: 0; font: 400 18px/1.45 var(--font-sans); color: var(--ink); }
  .smeta { margin: auto 0 0; font: 400 12px/1.4 var(--font-sans); color: var(--ink-faint); }
  .mini-edit { width: 26px; height: 26px; flex: none; border-radius: 50%; border: 1px solid var(--line-strong); background: var(--surface-raised); color: var(--ink); display: grid; place-items: center; padding: 0; cursor: pointer; }
  .mini-edit :global(svg) { width: 12px; height: 12px; }
  .stamp { position: absolute; z-index: 1; top: 22px; padding: 6px 12px; border-radius: 8px; border: 3px solid; background: var(--surface); font: 900 18px/1 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; pointer-events: none; }
  .stamp.save { right: 20px; color: var(--ok); border-color: var(--ok); transform: rotate(10deg); }
  .stamp.back { left: 20px; color: var(--caution); border-color: var(--caution); transform: rotate(-10deg); }
  .stamp.later { top: auto; bottom: 22px; left: 50%; transform: translateX(-50%); color: #6cb4ff; border-color: #6cb4ff; }
  .round { width: 44px; height: 44px; border-radius: 50%; border: 2px solid var(--line-strong); background: var(--surface); display: grid; place-items: center; padding: 0; cursor: pointer; }
  .round :global(svg) { width: 18px; height: 18px; }
  .round:disabled { cursor: default; }
  .round.no { color: var(--caution); border-color: var(--caution-soft); }
  .round.yes { color: #0f2216; background: var(--ok); border-color: var(--ok); }
  .round.later { color: #6cb4ff; border-color: #14263d; }
  .side { position: absolute; z-index: 3; box-shadow: 0 6px 18px rgba(0,0,0,.5); transition: opacity .2s ease-out; }
  .side-l { left: -22px; top: 50%; transform: translateY(-50%); }
  .side-r { right: -22px; top: 50%; transform: translateY(-50%); }
  .side-b { left: 50%; bottom: -22px; transform: translateX(-50%); }
  .lbl { position: absolute; top: calc(100% + 5px); left: 50%; transform: translateX(-50%); font: 700 11px/1 var(--font-sans); white-space: nowrap; pointer-events: none; text-shadow: 0 1px 6px rgba(0,0,0,.9); }
  .round.no .lbl { color: var(--caution); }
  .round.yes .lbl { color: var(--ok); }
  .round.later .lbl { color: #6cb4ff; }
  .empty { flex: 1; justify-content: center; display: flex; flex-direction: column; align-items: center; gap: 8px; text-align: center; padding: 40px 20px; font: 400 14px/1.45 var(--font-sans); color: var(--ink-muted); }
  .empty b { color: var(--ink); font-size: 16px; }
  .ring { width: 56px; height: 56px; border-radius: 50%; background: var(--ok-soft); color: var(--ok); display: grid; place-items: center; margin-bottom: 4px; }
  .ring.stash { background: #14263d; color: #6cb4ff; }
  .btn { display: flex; align-items: center; justify-content: center; min-height: 50px; margin-top: 10px; padding: 0 16px; border-radius: 12px; font: 700 14px/1 var(--font-sans); width: 100%; cursor: pointer; }
  .btn.outline { background: transparent; border: 1px solid var(--signal); color: var(--signal); }
  @media (prefers-reduced-motion: reduce) { .scard, .side { transition: none !important; } }
</style>
