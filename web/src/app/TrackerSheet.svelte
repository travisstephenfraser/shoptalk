<script lang="ts">
  // One question's journey: asked, sent to the shop, answered, approved by a lead, saved in Docs.
  import { onMount } from "svelte";
  import type { Api } from "../lib/api";
  import type { Thread } from "../lib/types";
  import { trackerRows } from "./flow";
  import { ICON } from "./icons";
  import Sheet from "./Sheet.svelte";

  let { api, postId, meId, back = "← Back", onBack }: {
    api: Pick<Api, "post">;
    postId: number;
    meId: string | null;
    back?: string;
    onBack: () => void;
  } = $props();

  let thread = $state<Thread | null>(null);
  let gone = $state(false);
  onMount(async () => {
    try {
      thread = await api.post(postId);
    } catch {
      gone = true;
    }
  });
  const rows = $derived(thread ? trackerRows(thread, meId) : []);
</script>

<Sheet label="Question tracker" {back} {onBack}>
  {#if gone}
    <h2 class="stitle">This question was taken back</h2>
    <p class="detail">Whoever asked it undid it, so it's no longer on the board.</p>
  {:else if thread}
    <h2 class="stitle st-user-text">{thread.question}</h2>
    <div class="timeline">
      {#each rows as r, i (i)}
        <div class="tl {r.state}">
          <div class="rail">
            <div class="mark">{#if r.state === "done"}{@html ICON.tick}{/if}</div>
            {#if i < rows.length - 1}<div class="line"></div>{/if}
          </div>
          <div class="txt">
            <b>{r.title}</b><span>{r.detail}</span>
            {#if r.quote}<div class="quote st-user-text">{r.quote}</div>{/if}
          </div>
        </div>
      {/each}
    </div>
  {/if}
  {#snippet foot()}
    <button type="button" class="btn primary" onclick={onBack}>Done</button>
  {/snippet}
</Sheet>

<style>
  .stitle { margin: 0; font: 800 26px/1.2 var(--font-sans); letter-spacing: -0.02em; color: var(--ink); text-wrap: balance; }
  .detail { margin: 0; font: 400 14px/1.45 var(--font-sans); color: var(--ink-muted); }
  .timeline { display: flex; flex-direction: column; margin-top: 6px; }
  .tl { display: flex; gap: 14px; }
  .rail { display: flex; flex-direction: column; align-items: center; width: 22px; flex: none; }
  .mark { width: 22px; height: 22px; border-radius: 50%; border: 2px solid var(--line-strong); display: grid; place-items: center; flex: none; }
  .tl.done .mark { background: var(--signal); border-color: var(--signal); color: var(--on-signal); }
  .tl.now .mark { border: 6px solid var(--signal); }
  .line { width: 2px; flex: 1; min-height: 18px; background: var(--line-strong); }
  .tl.done .line { background: var(--signal); }
  .txt { display: flex; flex-direction: column; gap: 3px; padding-bottom: 18px; flex: 1; min-width: 0; }
  .txt b { font: 700 15px/1.3 var(--font-sans); color: var(--ink); }
  .tl:not(.done):not(.now) .txt b { color: var(--ink-muted); }
  .txt span { font: 400 13px/1.4 var(--font-sans); color: var(--ink-muted); }
  .quote { margin-top: 6px; padding: 12px 14px; border-radius: 12px; background: var(--surface); border: 1px solid var(--line); font: 400 14px/1.45 var(--font-sans); color: var(--ink); }
  .btn { display: flex; align-items: center; justify-content: center; min-height: 50px; border-radius: 12px; border: 0; font: 700 14px/1 var(--font-sans); width: 100%; cursor: pointer; }
  .btn.primary { background: var(--signal); color: var(--on-signal); }
</style>
