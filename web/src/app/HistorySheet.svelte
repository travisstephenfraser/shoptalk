<script lang="ts">
  // A document's version history, after Notion's: a preview of the picked version with its changes
  // marked against the one before, the list of versions (who and when), and Restore, which adds a
  // new version so nothing is lost.
  import { onMount } from "svelte";
  import type { Api } from "../lib/api";
  import type { DocVersion, Employee, Note } from "../lib/types";
  import { clock, dayLabel, diffNotes, initials, versionLine } from "./flow";
  import Sheet from "./Sheet.svelte";

  let { api, doc, title, me, clockNow, onRestored, onBack }: {
    api: Pick<Api, "docHistory" | "restore">;
    doc: string;
    title: string;
    me: Employee | null;
    clockNow?: () => number;
    /** A version was restored (the shell shows Undo). */
    onRestored: (v: DocVersion) => void;
    onBack: () => void;
  } = $props();

  let versions = $state<DocVersion[] | null>(null);
  let sel = $state(0);
  let busy = $state(false);
  let problem = $state<string | null>(null);
  async function load() {
    try {
      versions = (await api.docHistory(doc)).versions;
      sel = 0;
    } catch {
      problem = "Couldn't load the history.";
    }
  }
  onMount(load);

  const when = (iso: string) => `${dayLabel(iso, clockNow ? clockNow() : Date.now())}, ${clock(iso)}`;
  const who = (v: DocVersion) => (v.actor.id === me?.id ? "You" : v.actor.name);
  const lower = (t: string) => t.charAt(0).toLowerCase() + t.slice(1);
  /** End a sentence once, even after a name like "Jordan R.". */
  const stop = (t: string) => (t.endsWith(".") ? t : `${t}.`);
  const written = (n: Note) => `Written by ${n.author.name}${n.edited_by ? `, edited by ${n.edited_by.name}` : ""}`;
  const v = $derived(versions?.[sel] ?? null);
  const rows = $derived(v && versions ? diffNotes(versions[sel + 1]?.notes ?? [], v.notes) : []);

  async function restore() {
    if (!v) return;
    busy = true;
    problem = null;
    try {
      const made = await api.restore(doc, v.id);
      await load();
      onRestored(made);
    } catch {
      problem = "Couldn't restore that version.";
    } finally {
      busy = false;
    }
  }
</script>

<Sheet label="Version history" back="← {title}" {onBack}>
  <h2 class="stitle">Version history</h2>
  {#if versions && versions.length === 0}
    <p class="detail">No changes yet. When a lead approves an answer for this doc, the note and who added it show up here.</p>
  {:else if v && versions}
    <div class="preview">
      <div class="ph">
        <b>{sel === 0 ? "Current version" : when(v.created_at)}</b>
        <span>{who(v)} {versionLine(v)}{sel === 0 ? `, ${lower(when(v.created_at))}` : ""}</span>
      </div>
      <h3>Shop notes</h3>
      {#if rows.length === 0}<p class="detail">No shop notes in this version.</p>{/if}
      {#each rows as r (r.kind + r.note.note_id)}
        <div class="chg" class:add={r.kind === "add"} class:del={r.kind === "del"}>
          {#if r.kind === "add"}<span class="lbl">Added</span>{:else if r.kind === "del"}<span class="lbl">Removed</span>{/if}
          <span class="t st-user-text">{r.note.text}</span>
          <span class="by">
            {#if r.kind === "add"}{stop(`Added by ${who(v) === "You" ? "you" : v.actor.name}`)} {stop(written(r.note))}
            {:else if r.kind === "del"}{stop(`Removed by ${who(v) === "You" ? "you" : v.actor.name}`)}
            {:else}{stop(written(r.note))}{/if}
          </span>
        </div>
      {/each}
    </div>
    <div class="day">{versions.length} {versions.length === 1 ? "version" : "versions"}</div>
    <div class="vlist">
      {#each versions as x, i (x.id)}
        <button type="button" class="ver" class:sel={i === sel} aria-pressed={i === sel} onclick={() => (sel = i)}>
          <div class="mini" class:lead={x.actor.role === "lead"}>{initials(x.actor.name)}</div>
          <div class="tx">
            <b>{when(x.created_at)}{#if i === 0}<span class="tag">Current</span>{/if}</b>
            <span>{who(x)} {versionLine(x)}</span>
          </div>
        </button>
      {/each}
    </div>
  {/if}
  {#if problem}<p class="problem" role="alert">{problem}</p>{/if}
  {#snippet foot()}
    {#if versions && versions.length > 0}
      {#if versions.length === 1}
        <p class="sub">This is the only version so far.</p>
      {:else if sel === 0}
        <p class="sub">This is the current version. Pick an older one to compare or restore it.</p>
      {:else if me?.role !== "lead"}
        <p class="sub">Only a lead can restore a version.</p>
      {:else}
        <button type="button" class="btn primary" disabled={busy} onclick={restore}>Restore this version</button>
        <p class="sub">Restoring adds a new version. Nothing is lost.</p>
      {/if}
    {/if}
  {/snippet}
</Sheet>

<style>
  .stitle { margin: 0; font: 800 22px/1.2 var(--font-sans); letter-spacing: -0.02em; color: var(--ink); }
  .detail { margin: 0; font: 400 13px/1.45 var(--font-sans); color: var(--ink-muted); }
  .problem { margin: 0; font: 400 13px/1.4 var(--font-sans); color: var(--caution); }
  .preview { display: flex; flex-direction: column; gap: 8px; padding: 14px; border-radius: 14px; background: var(--surface); border: 1px solid var(--line-strong); }
  .ph { display: flex; flex-direction: column; gap: 2px; padding-bottom: 10px; margin-bottom: 2px; border-bottom: 1px solid var(--line); }
  .ph b { font: 700 14px/1.3 var(--font-sans); color: var(--ink); }
  .ph span { font: 400 12px/1.3 var(--font-sans); color: var(--ink-muted); }
  h3 { margin: 0; font: 800 10px/1.2 var(--font-sans); letter-spacing: .1em; text-transform: uppercase; color: var(--ink-faint); }
  .chg { display: flex; flex-direction: column; gap: 3px; padding: 8px 10px; border-radius: 10px; border: 1px solid var(--line); font: 400 14px/1.45 var(--font-sans); color: var(--ink); }
  .chg.add { background: var(--ok-soft); border-color: var(--ok-soft); }
  .chg.del { background: var(--caution-soft); border-color: var(--caution-soft); }
  .chg.del .t { text-decoration: line-through; color: var(--ink-muted); }
  .lbl { font: 800 10px/1.2 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; }
  .chg.add .lbl { color: var(--ok); }
  .chg.del .lbl { color: var(--caution); }
  .by { font: 400 11px/1.3 var(--font-sans); color: var(--ink-muted); }
  .day { margin-top: 8px; font: 800 10px/1.2 var(--font-sans); letter-spacing: .1em; text-transform: uppercase; color: var(--ink-faint); }
  .vlist { display: flex; flex-direction: column; gap: 6px; }
  .ver { display: flex; align-items: center; gap: 12px; width: 100%; padding: 10px 12px; border-radius: 12px; border: 1px solid var(--line); background: transparent; text-align: left; color: var(--ink); cursor: pointer; }
  .ver.sel { border-color: var(--signal); background: var(--surface); }
  .mini { width: 28px; height: 28px; border-radius: 50%; background: var(--surface-raised); font: 800 10px/1 var(--font-sans); display: grid; place-items: center; flex: none; }
  .mini.lead { background: var(--ok-soft); color: var(--ok); }
  .tx { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
  .tx b { display: flex; align-items: center; gap: 8px; font: 700 13px/1.3 var(--font-sans); }
  .tx span { font: 400 12px/1.3 var(--font-sans); color: var(--ink-muted); }
  .tag { padding: 2px 6px; border-radius: 6px; font: 800 9px/1.3 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; background: var(--surface-raised); color: var(--ink-muted); }
  .sub { margin: 0; text-align: center; font: 400 12px/1.4 var(--font-sans); color: var(--ink-muted); }
  .btn { display: flex; align-items: center; justify-content: center; min-height: 50px; border-radius: 12px; border: 0; font: 700 14px/1 var(--font-sans); width: 100%; cursor: pointer; }
  .btn.primary { background: var(--signal); color: var(--on-signal); }
  .btn:disabled { opacity: .45; cursor: default; }
</style>
