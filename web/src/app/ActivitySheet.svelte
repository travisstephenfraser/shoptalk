<script lang="ts">
  // Your activity, opened from the avatar: every change you made, grouped by day, newest first. Undo
  // reverts one (git-revert style: it adds a step, nothing is erased) while nobody has built on it
  // yet. A question you asked shows its status (a tick once answered, an hourglass while waiting),
  // which opens its tracker.
  import { onMount } from "svelte";
  import type { Api } from "../lib/api";
  import type { ActivityEntry, Employee } from "../lib/types";
  import { activityLine, blockedText, clock, dayLabel, initials } from "./flow";
  import { ICON } from "./icons";
  import Sheet from "./Sheet.svelte";

  let { api, me, titles = {}, clockNow, onSwitch, onTrack, onChanged, onBack }: {
    api: Pick<Api, "activity" | "undo">;
    me: Employee;
    titles?: Record<string, string>;
    clockNow?: () => number;
    onSwitch: () => void;
    onTrack: (postId: number) => void;
    /** Something was undone: the shell re-reads the board. */
    onChanged: (message: string) => void;
    onBack: () => void;
  } = $props();

  let entries = $state<ActivityEntry[] | null>(null);
  let failed = $state(false);
  let busy = $state<number | null>(null);
  async function load() {
    try {
      entries = (await api.activity()).entries;
      failed = false;
    } catch {
      failed = true;
    }
  }
  onMount(load);

  const byId = $derived(new Map((entries ?? []).map((e) => [e.id, e])));
  const days = $derived.by(() => {
    const out: { day: string; items: ActivityEntry[] }[] = [];
    const now = clockNow ? clockNow() : Date.now();
    // Newest first by time, so each day is one group even when ids and times disagree.
    const sorted = [...(entries ?? [])].sort((a, b) => b.created_at.localeCompare(a.created_at) || b.id - a.id);
    for (const e of sorted) {
      const day = dayLabel(e.created_at, now);
      if (out.at(-1)?.day !== day) out.push({ day, items: [] });
      out.at(-1)!.items.push(e);
    }
    return out;
  });

  async function undo(e: ActivityEntry) {
    busy = e.id;
    try {
      await api.undo(e.id);
      onChanged("Undone.");
    } catch {
      onChanged("Couldn't undo that. Someone may have built on it.");
    } finally {
      busy = null;
      await load();
    }
  }
</script>

<Sheet label="Your activity" {onBack}>
  {#snippet right()}
    <button type="button" class="pill" onclick={onSwitch}>Switch person</button>
  {/snippet}
  <div class="prof">
    <div class="avatar big" class:lead={me.role === "lead"}>{initials(me.name)}</div>
    <div class="who"><b>{me.name}</b><span>{me.role === "lead" ? "Lead" : "Technician"}, {me.bay}</span></div>
  </div>
  <h2 class="stitle">Your activity</h2>
  {#if failed}
    <p class="detail">Couldn't load your activity. <button type="button" class="link" onclick={load}>Try again</button></p>
  {:else if entries && entries.length === 0}
    <p class="detail">Nothing yet. What you ask, answer and approve shows up here.</p>
  {/if}
  <div>
    {#each days as d (d.day)}
      <div class="day">{d.day}</div>
      {#each d.items as e (e.id)}
        {@const line = activityLine(e, e.undo_of ? byId.get(e.undo_of) : undefined, titles)}
        {@const asked = e.kind === "question" && !e.undone && e.status !== null && e.post_id !== null}
        <div class="act" class:undone={e.undone}>
          <div class="ic {line.tone}">{@html ICON[line.icon]}</div>
          <div class="tx">
            <b>{line.text}</b>
            {#if line.sub}<span>{line.sub}</span>{/if}
            <small>{clock(e.created_at)}</small>
          </div>
          {#if e.kind !== "undo"}
            <div class="act-btns">
              {#if asked}
                {@const waiting = e.status === "open"}
                <button type="button" class="undo-btn {waiting ? 'wait' : 'done'}" aria-label="{waiting ? 'Waiting for an answer' : 'Answered'}. See status" onclick={() => onTrack(e.post_id!)}>
                  {@html waiting ? ICON.wait : ICON.tick}
                </button>
              {/if}
              {#if e.undone}
                <span class="tag">Undone</span>
              {:else if e.undoable}
                <button type="button" class="undo-btn" aria-label="Undo: {line.text}" disabled={busy !== null} onclick={() => undo(e)}>{@html ICON.undo}</button>
              {:else if !asked && e.blocked && blockedText(e.blocked)}
                <span class="nope">{blockedText(e.blocked)}</span>
              {/if}
            </div>
          {/if}
        </div>
      {/each}
    {/each}
  </div>
</Sheet>

<style>
  .pill { height: 36px; padding: 0 14px; border-radius: 999px; border: 1px solid var(--line); background: var(--surface); font: 700 13px/1 var(--font-sans); color: var(--ink-muted); cursor: pointer; }
  .prof { display: flex; align-items: center; gap: 12px; }
  .avatar { width: 52px; height: 52px; border-radius: 50%; background: var(--surface-raised); color: var(--ink); font: 800 16px/1 var(--font-sans); display: grid; place-items: center; }
  .avatar.lead { background: var(--ok-soft); color: var(--ok); }
  .who { display: flex; flex-direction: column; gap: 2px; }
  .who b { font: 800 17px/1.2 var(--font-sans); color: var(--ink); }
  .who span { font: 400 12px/1.3 var(--font-sans); color: var(--ink-muted); }
  .stitle { margin: 6px 0 0; font: 800 22px/1.2 var(--font-sans); letter-spacing: -0.02em; color: var(--ink); }
  .detail { margin: 0; font: 400 13px/1.45 var(--font-sans); color: var(--ink-muted); }
  .link { background: none; border: 0; padding: 0; font: inherit; color: var(--signal); cursor: pointer; }
  .day { margin-top: 8px; font: 800 10px/1.2 var(--font-sans); letter-spacing: .1em; text-transform: uppercase; color: var(--ink-faint); }
  .act { display: flex; gap: 12px; align-items: center; padding: 12px 0; border-bottom: 1px solid var(--line); }
  .ic { width: 30px; height: 30px; border-radius: 50%; display: grid; place-items: center; flex: none; background: var(--surface-raised); color: var(--ink-muted); }
  .ic :global(svg) { width: 14px; height: 14px; }
  .ic.ok { background: var(--ok-soft); color: var(--ok); }
  .ic.cau { background: var(--caution-soft); color: var(--caution); }
  .ic.sig { background: var(--signal); color: var(--on-signal); }
  .tx { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
  .tx b { font: 600 14px/1.35 var(--font-sans); color: var(--ink); }
  .tx span { font: 400 13px/1.4 var(--font-sans); color: var(--ink-muted); overflow-wrap: anywhere; }
  .tx small { font: 400 11px/1.2 var(--font-sans); color: var(--ink-faint); }
  .act.undone .tx b, .act.undone .tx span { text-decoration: line-through; color: var(--ink-faint); }
  .act-btns { flex: none; display: flex; align-items: center; gap: 8px; }
  .undo-btn { flex: none; width: 36px; height: 36px; border-radius: 50%; border: 1px solid var(--line-strong); background: var(--surface); color: var(--ink); display: grid; place-items: center; padding: 0; cursor: pointer; }
  .undo-btn :global(svg) { width: 16px; height: 16px; }
  .undo-btn.done { color: var(--ok); background: var(--ok-soft); border-color: var(--ok-soft); }
  .undo-btn.wait { color: var(--ink-muted); }
  .undo-btn:disabled { opacity: .5; cursor: default; }
  .tag { flex: none; padding: 4px 8px; border-radius: 6px; font: 800 10px/1.3 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; background: var(--surface-raised); color: var(--ink-muted); }
  .nope { flex: none; max-width: 92px; text-align: right; font: 400 11px/1.3 var(--font-sans); color: var(--ink-faint); }
</style>
