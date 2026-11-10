<script lang="ts">
  // The contact directory, scoped by the Docs vehicle filter ("All vehicles" sends no vehicle).
  // A failed load shows the outage pattern here only; the rest of Docs is untouched.
  import type { Api } from "../lib/api";
  import type { Contact } from "../lib/types";
  import TooLoud from "../ask/TooLoud.svelte";
  import ContactList from "./ContactList.svelte";
  import { SYNTHETIC_CONTACTS } from "./docs";

  let {
    api,
    vehicles,
    filter,
    onFilter,
    onBack,
  }: {
    api: Pick<Api, "contacts">;
    vehicles: string[];
    filter: string | null;
    onFilter: (v: string | null) => void;
    onBack: () => void;
  } = $props();

  let contacts = $state<Contact[]>([]);
  let failed = $state(false);
  let loaded = $state(false);
  const chips = $derived<[string | null, string][]>([...vehicles.map((v): [string, string] => [v, v]), [null, "All vehicles"]]);

  let seq = 0;
  async function load() {
    const mine = ++seq;
    failed = false;
    try {
      const r = await api.contacts(filter ? { vehicle: filter } : {});
      if (mine !== seq) return;
      contacts = r.contacts;
      loaded = true;
    } catch {
      if (mine !== seq) return;
      failed = true;
    }
  }
  $effect(() => {
    filter; // reload when the filter changes
    void load();
  });
</script>

<div class="view">
  <button type="button" class="back" onclick={onBack}>‹ Docs</button>
  <h2>Contacts</h2>
  <span class="st-status is-board">{SYNTHETIC_CONTACTS}</span>
  <div class="st-chips" role="group" aria-label="Vehicle">
    {#each chips as [v, label] (label)}
      <button type="button" class="st-chip" class:is-on={filter === v} aria-pressed={filter === v} onclick={() => onFilter(v)}>{label}</button>
    {/each}
  </div>
  {#if failed}
    <TooLoud tone="outage" title="Couldn't load the contacts." body="Check that ShopTalk is running, then try again." onRetry={load} />
  {:else if loaded && contacts.length === 0}
    <p class="empty">No contacts for this vehicle.</p>
  {:else}
    <ContactList {contacts} grouped />
  {/if}
</div>

<style>
  .view { display: flex; flex-direction: column; gap: var(--space-2); padding-bottom: var(--space-4); }
  .back { align-self: flex-start; background: none; border: 0; padding: 0; min-height: var(--size-touch); font: 600 12px/1.2 var(--font-sans); color: var(--link); cursor: pointer; }
  h2 { margin: 0; font: 800 18px/1.2 var(--font-sans); color: var(--ink); }
  .st-status { align-self: flex-start; }
  .st-chip { cursor: pointer; font-family: inherit; }
  .empty { margin: 0; font: 400 13px/1.4 var(--font-sans); color: var(--ink-faint); }
</style>
