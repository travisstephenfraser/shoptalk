<script lang="ts">
  // A question sent to the shop, as the newest card in the Ask feed: its stage, four bars (Sent,
  // Answered, Approved, Saved) and, once someone answers, who answered and what they said. Tapping
  // it opens the full tracker.
  import type { Api } from "../lib/api";
  import type { Answer, Status } from "../lib/types";
  import { initials, stageName } from "../app/flow";

  let {
    api,
    postId,
    question,
    status,
    answerCount = 0,
    meId = null,
    onOpen,
  }: {
    api: Pick<Api, "post">;
    postId: number;
    question: string;
    status: Status;
    answerCount?: number;
    meId?: string | null;
    onOpen: (postId: number) => void;
  } = $props();

  let reply = $state<Answer | null>(null);
  async function load() {
    try {
      const t = await api.post(postId);
      const approved = t.approval ? t.answers.find((a) => a.id === t.approval!.answer_id) : null;
      reply = approved ?? t.answers[0] ?? null;
    } catch {
      reply = null;
    }
  }
  // Re-read the reply whenever the post moves on.
  $effect(() => {
    void status;
    void answerCount;
    void load();
  });

  const reached = $derived(status === "open" ? 1 : status === "answered" ? 2 : 4);
  const BARS = ["Sent", "Answered", "Approved", "Saved"];
  const who = (a: Answer) => (a.author.id === meId ? "You" : a.author.name);
</script>

<button type="button" class="track" class:hot={status !== "open"} onclick={() => onOpen(postId)}>
  <div class="top">
    <div class="q st-user-text">{question}</div>
    <span class="tag" class:wait={status === "open"} class:ok={status === "approved"}>{stageName(status)}</span>
  </div>
  <div class="bars">
    {#each BARS as name, i (name)}
      <div><i class:on={i < reached}></i><span class:on={i === reached - 1}>{name}</span></div>
    {/each}
  </div>
  {#if reply && status !== "open"}
    <div class="reply">
      <div class="mini">{initials(reply.author.name)}</div>
      <div>
        <b>{who(reply)} answered</b><p class="st-user-text">{reply.text}</p>
        {#if reply.edited_by}<small class="edited">Edited by {reply.edited_by.id === meId ? "you" : reply.edited_by.name} when approving</small>{/if}
      </div>
    </div>
  {:else}
    <p class="detail">Everyone on shift can see it. You'll see the answer here.</p>
  {/if}
</button>

<style>
  .track { display: flex; flex-direction: column; gap: 12px; padding: 14px; border-radius: 14px; background: var(--surface); border: 1px solid var(--line); text-align: left; width: 100%; color: var(--ink); cursor: pointer; }
  .track.hot { border-color: var(--signal); }
  .top { display: flex; justify-content: space-between; gap: 10px; align-items: flex-start; }
  .q { font: 600 15px/1.35 var(--font-sans); }
  .tag { flex: none; padding: 4px 8px; border-radius: 6px; font: 800 10px/1.3 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; background: var(--signal); color: var(--on-signal); }
  .tag.wait { background: var(--surface-raised); color: var(--ink); }
  .tag.ok { background: var(--ok); color: #0f2216; }
  .bars { display: flex; gap: 4px; }
  .bars div { flex: 1; display: flex; flex-direction: column; gap: 6px; }
  .bars i { display: block; height: 4px; border-radius: 2px; background: var(--line-strong); }
  .bars i.on { background: var(--signal); }
  .bars span { font: 600 11px/1.2 var(--font-sans); color: var(--ink-faint); }
  .bars span.on { color: var(--ink); font-weight: 700; }
  .reply { display: flex; gap: 10px; }
  .mini { width: 28px; height: 28px; border-radius: 50%; background: var(--surface-raised); font: 800 10px/1 var(--font-sans); display: grid; place-items: center; flex: none; }
  .reply b { display: block; font: 700 12px/1.3 var(--font-sans); margin-bottom: 2px; }
  .reply p { margin: 0; font: 400 13px/1.4 var(--font-sans); color: var(--ink-muted); }
  .edited { display: block; margin-top: 4px; font: 600 11px/1.3 var(--font-sans); color: var(--ink-faint); }
  .detail { margin: 0; font: 400 13px/1.45 var(--font-sans); color: var(--ink-muted); }
</style>
