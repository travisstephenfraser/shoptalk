<script lang="ts">
  // Improve an answer before approving it: the lead's edit replaces the text, and the original is
  // kept in the activity log so Undo can bring it back.
  import type { Answer, Post } from "../lib/types";
  import Sheet from "./Sheet.svelte";

  let { post, answer, busy = false, onSave, onCancel }: {
    post: Post;
    answer: Answer;
    busy?: boolean;
    onSave: (text: string) => void;
    onCancel: () => void;
  } = $props();

  let draft = $state("");
  $effect.pre(() => {
    draft = answer.text;
  });
</script>

<Sheet label="Edit before saving" back="Cancel" onBack={onCancel}>
  <span class="eyebrow">Improve before saving</span>
  <h2 class="stitle">{post.kind === "tip" ? `Tip from ${post.author.name}` : post.question}</h2>
  <!-- svelte-ignore a11y_autofocus -->
  <textarea aria-label="Answer to save" autofocus bind:value={draft}></textarea>
  <p class="detail">Add what's missing or fix what's wrong. Your edit is saved with credit to both of you.</p>
  {#snippet foot()}
    <button type="button" class="btn primary" disabled={!draft.trim() || busy} onclick={() => onSave(draft.trim())}>Save to shop notes</button>
  {/snippet}
</Sheet>

<style>
  .eyebrow { font: 800 10px/1.2 var(--font-sans); letter-spacing: .1em; text-transform: uppercase; color: var(--signal); }
  .stitle { margin: 0; font: 800 26px/1.2 var(--font-sans); letter-spacing: -0.02em; color: var(--ink); text-wrap: balance; }
  textarea { width: 100%; min-height: 130px; resize: vertical; border-radius: 12px; border: 2px solid var(--signal); background: var(--surface); color: var(--ink); font: 400 16px/1.5 var(--font-sans); padding: 12px 14px; }
  textarea:focus-visible { outline: none; }
  .detail { margin: 0; font: 400 13px/1.45 var(--font-sans); color: var(--ink-muted); }
  .btn { display: flex; align-items: center; justify-content: center; min-height: 50px; border-radius: 12px; border: 0; font: 700 14px/1 var(--font-sans); width: 100%; cursor: pointer; }
  .btn.primary { background: var(--signal); color: var(--on-signal); }
  .btn:disabled { opacity: .45; cursor: default; }
</style>
