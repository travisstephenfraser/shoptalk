<script lang="ts">
  // Contact rows: name, kind, phone as plain text (no tel: link; the numbers are invented), hours,
  // who keeps the entry, and a note. With `grouped`, a heading per kind in the order they arrive.
  import type { Contact } from "../lib/types";

  let { contacts, grouped = false }: { contacts: Contact[]; grouped?: boolean } = $props();

  const groups = $derived.by(() => {
    if (!grouped) return [{ kind: null as string | null, rows: contacts }];
    const kinds = [...new Set(contacts.map((c) => c.kind))];
    return kinds.map((kind) => ({ kind: kind as string | null, rows: contacts.filter((c) => c.kind === kind) }));
  });
</script>

{#each groups as g (g.kind ?? "")}
  <div class="grp">
    {#if g.kind}<h3 class="group">{g.kind}</h3>{/if}
    {#each g.rows as c (c.id)}
      <div class="contact">
        <span class="n">{c.name}</span>
        <span class="k">{c.kind}</span>
        <span class="p">{c.phone}</span>
        <span class="m">{c.hours}</span>
        <span class="m">Kept by {c.owner}</span>
        <span class="note">{c.note}</span>
      </div>
    {/each}
  </div>
{/each}

<style>
  .grp { display: flex; flex-direction: column; gap: var(--space-2); }
  .group { margin: var(--space-2) 0 0; font: 800 10px/1.2 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; color: var(--ink-faint); }
  .contact { display: flex; flex-direction: column; gap: 2px; padding: 11px 12px; box-sizing: border-box; border-radius: var(--radius-md); background: var(--surface); border: 1px solid var(--line); }
  .n { font: 700 14px/1.25 var(--font-sans); color: var(--ink); }
  .k { font: 600 11px/1.3 var(--font-sans); color: var(--ink-muted); }
  .p { font: 700 15px/1.3 var(--font-sans); color: var(--ink); font-variant-numeric: tabular-nums; }
  .m { font: 400 11px/1.3 var(--font-sans); color: var(--ink-faint); }
  .note { margin-top: 2px; font: 400 12px/1.4 var(--font-sans); color: var(--ink-muted); }
</style>
