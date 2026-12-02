<script lang="ts">
  // A question the shop's documents don't cover. ShopTalk won't guess: the question itself is shown
  // large, editable in place (the pencil), with Send to the shop beside Cancel, so sending is one tap
  // and never forced. Cancel keeps it to yourself, and it can still be sent afterwards.
  import { tick, untrack } from "svelte";
  import { ICON } from "../app/icons";

  let {
    text,
    editable = true,
    dismissed = false,
    busy = false,
    related = null,
    onSend,
    onDismiss,
    onReopen,
    onOpenRelated,
    onBrowseDocs,
  }: {
    text: string;
    /** False in a scripted session: only the catalog line can be sent. */
    editable?: boolean;
    dismissed?: boolean;
    busy?: boolean;
    /** A related (not identical) question already on the board. */
    related?: { post_id: number } | null;
    onSend: (text: string) => void;
    onDismiss: () => void;
    onReopen: () => void;
    onOpenRelated?: (postId: number) => void;
    onBrowseDocs?: () => void;
  } = $props();

  const sentence = (t: string) => {
    const s = t.trim();
    const c = s.charAt(0).toUpperCase() + s.slice(1);
    return /[?.!]$/.test(c) ? c : `${c}?`;
  };

  let editing = $state(false);
  let draft = $state(untrack(() => text));
  let field = $state<HTMLTextAreaElement | undefined>();
  let original = "";

  async function toggle() {
    if (!editing) {
      original = draft;
      editing = true;
      await tick();
      field?.focus();
      field?.setSelectionRange(draft.length, draft.length);
    } else {
      if (!draft.trim()) draft = original;
      editing = false;
    }
  }
</script>

<section class="latest" aria-label="Not in the manuals">
  {#if dismissed}
    <p class="asked st-user-text">You asked <b>"{draft}"</b></p>
    <span class="badge">Not in the manuals</span>
    <p class="detail">Not sent. Nobody else saw it.</p>
    <button type="button" class="src" onclick={onReopen}>Send it to the shop after all</button>
  {:else}
    <p class="asked">You asked</p>
    <div class="qrow">
      {#if editing}
        <textarea
          class="qbig"
          rows="2"
          aria-label="Your question"
          bind:this={field}
          bind:value={draft}
          onkeydown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              void toggle();
            }
          }}
        ></textarea>
      {:else}
        <p class="qbig st-user-text">{sentence(draft)}</p>
      {/if}
      {#if editable}
        <button type="button" class="mini-edit" aria-label={editing ? "Done editing" : "Edit your question"} onclick={toggle}>
          {@html editing ? ICON.tick : ICON.pencil}
        </button>
      {/if}
    </div>
    <span class="badge">Not in the manuals</span>
    {#if related}
      <button type="button" class="src" onclick={() => onOpenRelated?.(related.post_id)}>A related question is already on the board</button>
    {/if}
    <div class="choice">
      <button type="button" class="btn ghost" onclick={onDismiss}>Cancel</button>
      <button type="button" class="btn primary" disabled={busy || !draft.trim()} onclick={() => onSend(draft.trim())}>
        {busy ? "Sending…" : "Send to the shop"}
      </button>
    </div>
    {#if onBrowseDocs}
      <button type="button" class="src quiet" onclick={onBrowseDocs}>Or look through the docs yourself</button>
    {/if}
  {/if}
</section>

<style>
  .latest { display: flex; flex-direction: column; gap: 8px; padding: 12px 4px 0; }
  .latest p { margin: 0; }
  .asked { font: 400 13px/1.4 var(--font-sans); color: var(--ink-muted); }
  .asked b { color: var(--ink); font-weight: 600; }
  .qrow { display: flex; align-items: flex-start; gap: 10px; }
  .qbig { flex: 1; min-width: 0; margin: 0; font: 800 24px/1.25 var(--font-sans); letter-spacing: -0.015em; color: var(--ink); text-wrap: pretty; }
  textarea.qbig { width: 100%; resize: none; padding: 8px 10px; border: 2px solid var(--signal); border-radius: 12px; background: var(--surface); font: 800 22px/1.25 var(--font-sans); }
  textarea.qbig:focus-visible { outline: none; }
  .mini-edit { width: 36px; height: 36px; flex: none; margin-top: 2px; border-radius: 50%; border: 1px solid var(--line-strong); background: var(--surface-raised); color: var(--ink); display: grid; place-items: center; padding: 0; cursor: pointer; }
  .mini-edit :global(svg) { width: 15px; height: 15px; }
  .badge { align-self: flex-start; padding: 4px 8px; border-radius: 6px; background: var(--caution-soft); color: var(--caution); font: 800 10px/1.3 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; }
  .detail { font: 400 14px/1.45 var(--font-sans); color: var(--ink-muted); }
  .src { align-self: flex-start; background: none; border: 0; padding: 0; min-height: 28px; font: 500 12px/1.3 var(--font-sans); color: var(--signal); text-decoration: underline; text-decoration-color: color-mix(in srgb, var(--signal) 40%, transparent); text-underline-offset: 3px; cursor: pointer; }
  .src.quiet { align-self: center; color: var(--ink-muted); text-decoration-color: var(--line-strong); }
  .choice { display: flex; gap: 8px; padding-top: 4px; }
  .btn { display: flex; align-items: center; justify-content: center; min-height: 50px; padding: 0 16px; border-radius: 12px; border: 1px solid var(--line-strong); background: var(--surface-raised); font: 700 14px/1 var(--font-sans); color: var(--ink); cursor: pointer; }
  .btn.primary { flex: 1; background: var(--signal); border-color: var(--signal); color: var(--on-signal); }
  .btn.primary:disabled { opacity: .45; cursor: default; }
  .btn.ghost { background: transparent; color: var(--ink-muted); padding: 0 18px; }
</style>
