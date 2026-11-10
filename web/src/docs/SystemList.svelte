<script lang="ts">
  // One system's jobs for the chosen vehicle, with the board threads tagged with that system under
  // their own heading, apart from the documents.
  import { onMount } from "svelte";
  import type { Api } from "../lib/api";
  import type { Contact, DocSummary, Post } from "../lib/types";
  import BoardCard from "../board/BoardCard.svelte";
  import ContactList from "./ContactList.svelte";
  import { SYNTHETIC_CONTACTS, docCounts, docFits } from "./docs";

  let {
    api,
    system,
    docs,
    vehicle,
    onBack,
    onOpenDoc,
    onOpenBoard,
  }: {
    api: Pick<Api, "posts" | "contacts">;
    system: string;
    docs: DocSummary[];
    vehicle: string | null;
    onBack: () => void;
    onOpenDoc: (doc: string) => void;
    onOpenBoard: (postId: number, tip: boolean) => void;
  } = $props();

  let posts = $state<Post[]>([]);
  let contacts = $state<Contact[]>([]);
  const jobs = $derived(docs.filter((d) => d.system === system && docFits(d, vehicle)));

  onMount(() => {
    api.posts({ system, ...(vehicle ? { vehicle } : {}) }).then((r) => (posts = r.posts), () => {});
    api.contacts({ system, ...(vehicle ? { vehicle } : {}) }).then((r) => (contacts = r.contacts), () => {});
  });
</script>

<div class="list">
  <button type="button" class="back" onclick={onBack}>‹ Docs</button>
  <p class="crumb">Docs › <b>{system}</b>{vehicle ? ` · ${vehicle}` : ""}</p>
  <h2>{system}</h2>
  {#if jobs.length === 0}
    <p class="empty">No documents for this system and vehicle.</p>
  {/if}
  {#each jobs as d (d.doc)}
    <button type="button" class="job" onclick={() => onOpenDoc(d.doc)}>
      <span class="t">{d.title}</span>
      <span class="m">{docCounts(d)}</span>
    </button>
  {/each}
  {#if contacts.length}
    <section class="contact-block" aria-labelledby="who-to-call">
      <h3 class="lbl" id="who-to-call">Who to call</h3>
      <span class="st-status is-board">{SYNTHETIC_CONTACTS}</span>
      <ContactList {contacts} />
    </section>
  {/if}
  {#if posts.length}
    <section class="board-block" aria-label="On the board">
      <h3 class="lbl">On the board · {system}</h3>
      <span class="st-status is-board">Simulated roles</span>
      <div class="cards">
        {#each posts as p (p.id)}
          <BoardCard post={p} now={Date.now()} onOpen={onOpenBoard} />
        {/each}
      </div>
    </section>
  {/if}
</div>

<style>
  .list { display: flex; flex-direction: column; gap: var(--space-2); padding-bottom: var(--space-4); }
  .back { align-self: flex-start; background: none; border: 0; padding: 0; min-height: var(--size-touch); font: 600 12px/1.2 var(--font-sans); color: var(--link); cursor: pointer; }
  .crumb { margin: 0; font: 400 11px/1.3 var(--font-sans); color: var(--ink-faint); }
  .crumb b { color: var(--ink-muted); }
  h2 { margin: 0; font: 800 18px/1.2 var(--font-sans); color: var(--ink); }
  .empty { margin: 0; font: 400 13px/1.4 var(--font-sans); color: var(--ink-faint); }
  .job { display: flex; flex-direction: column; gap: 2px; text-align: left; font: inherit; cursor: pointer; padding: 11px 12px; min-height: var(--size-touch); box-sizing: border-box; border-radius: var(--radius-md); background: var(--surface); border: 1px solid var(--line); }
  .job .t { font: 700 14px/1.25 var(--font-sans); color: var(--ink); }
  .job .m { font: 400 11px/1.3 var(--font-sans); color: var(--ink-faint); }
  .board-block { margin-top: var(--space-3); display: flex; flex-direction: column; gap: var(--space-2); }
  .lbl { margin: 0; font: 800 10px/1.2 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; color: var(--ink-faint); }
  .contact-block { margin-top: var(--space-3); display: flex; flex-direction: column; gap: var(--space-2); }
  .contact-block .st-status { align-self: flex-start; }
  .cards { display: flex; flex-direction: column; gap: var(--space-2); }
</style>
