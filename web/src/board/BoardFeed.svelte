<script lang="ts">
  // The board feed: filter chips in one scrolling row, then the cards, newest first as the server
  // sends them. It opens on Open. Answered means "has answers": answered or Lead OK. The server's
  // status filter takes one value, so Answered asks without it and keeps the posts that have answers.
  import type { Api } from "../lib/api";
  import type { Employee, Post, PostFilter } from "../lib/types";
  import BoardCard from "./BoardCard.svelte";

  let {
    api,
    employee,
    vehicles,
    systems,
    now,
    onOpen,
    onRecordTip,
  }: {
    api: Pick<Api, "posts">;
    employee: Employee;
    vehicles: string[];
    systems: string[];
    now?: () => number;
    onOpen: (id: number, tip: boolean) => void;
    /** Team mode: Record a tip opens the tip composer. Absent, the button is not shown. */
    onRecordTip?: () => void;
  } = $props();

  let status = $state<"open" | "answered" | null>("open");
  let mine = $state(false);
  let vehicle = $state<string | null>(null);
  let system = $state<string | null>(null);
  let posts = $state<Post[]>([]);
  let loaded = $state(false);
  let failed = $state(false);
  let at = $state(Date.now());

  const filter = $derived.by((): PostFilter => {
    const f: PostFilter = {};
    if (status === "open") f.status = "open";
    if (mine) f.author_id = employee.id;
    if (vehicle) f.vehicle = vehicle;
    if (system) f.system = system;
    return f;
  });

  let latest = 0;
  let shownFor = $state<typeof status>(null);
  const shown = $derived(
    shownFor === "answered" ? posts.filter((p) => p.status !== "open") : shownFor === "open" ? posts.filter((p) => p.status === "open") : posts,
  );
  async function load(f: PostFilter, st: typeof status) {
    const mineCall = ++latest;
    failed = false;
    try {
      const r = await api.posts(f);
      if (mineCall !== latest) return; // a newer filter's result wins
      posts = r.posts;
      shownFor = st;
      at = now ? now() : Date.now();
      loaded = true;
    } catch {
      if (mineCall === latest) failed = true;
    }
  }
  $effect(() => {
    void load(filter, status);
  });

  const toggle = <T,>(cur: T | null, v: T) => (cur === v ? null : v);
</script>

<section class="feed" aria-label="Board">
  <span class="st-status is-board sim">Simulated roles</span>
  {#if onRecordTip}
    <div class="st-actions is-single">
      <button type="button" class="st-btn" onclick={onRecordTip}>Record a tip</button>
    </div>
  {/if}
  <div class="st-chips" role="group" aria-label="Filters">
    <button type="button" class="st-chip" class:is-on={status === "open"} aria-pressed={status === "open"} onclick={() => (status = toggle(status, "open"))}>Open</button>
    <button type="button" class="st-chip" class:is-on={mine} aria-pressed={mine} onclick={() => (mine = !mine)}>Mine</button>
    <button type="button" class="st-chip" class:is-on={status === "answered"} aria-pressed={status === "answered"} onclick={() => (status = toggle(status, "answered"))}>Answered</button>
    {#each vehicles as v (v)}
      <button type="button" class="st-chip" class:is-on={vehicle === v} aria-pressed={vehicle === v} onclick={() => (vehicle = toggle(vehicle, v))}>{v}</button>
    {/each}
    {#each systems as s (s)}
      <button type="button" class="st-chip" class:is-on={system === s} aria-pressed={system === s} onclick={() => (system = toggle(system, s))}>{s}</button>
    {/each}
  </div>
  {#if failed}
    <p class="empty">Couldn't load the board. Check that ShopTalk is running.</p>
  {:else if loaded && shown.length === 0}
    <p class="empty">No questions match these filters.</p>
  {/if}
  <div class="cards">
    {#each shown as post (post.id)}
      <BoardCard {post} now={at} {onOpen} />
    {/each}
  </div>
</section>

<style>
  .feed { display: flex; flex-direction: column; gap: var(--space-2); }
  .sim { align-self: flex-start; }
  .st-chip { cursor: pointer; min-height: 30px; }
  .st-chips { padding-right: 28px; }
  .cards { display: flex; flex-direction: column; gap: var(--space-2); }
  .empty { margin: 0; font: 400 12px/1.4 var(--font-sans); color: var(--ink-faint); }
</style>
