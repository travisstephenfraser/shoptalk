<script lang="ts">
  // The Docs tab: home, system list, outline, passage and search. The shell owns the view so Ask can
  // open a passage or a prefilled search directly.
  import { onMount, untrack } from "svelte";
  import { tipVehicle, type Draft } from "../board/board";
  import type { Session } from "../lib/session";
  import type { DocSummary } from "../lib/types";
  import type { DocsApi } from "../shell";
  import TooLoud from "../ask/TooLoud.svelte";
  import DocOutline from "./DocOutline.svelte";
  import ContactsView from "./ContactsView.svelte";
  import DocsHome from "./DocsHome.svelte";
  import PassageView from "./PassageView.svelte";
  import SearchView from "./SearchView.svelte";
  import SystemList from "./SystemList.svelte";
  import { askAbout, handoffVehicle, isAll, type DocsView } from "./docs";

  let {
    api,
    session,
    view,
    onView,
    onGoAsk,
    onPostToBoard,
    onOpenBoard,
    onRecordTip,
  }: {
    api: DocsApi;
    session: Session;
    view: DocsView;
    onView: (v: DocsView) => void;
    /** "Ask about this" set the vehicle and job: show the Ask tab. */
    onGoAsk: () => void;
    onPostToBoard: (d: Draft) => void;
    onOpenBoard: (postId: number, tip?: boolean) => void;
    /** Team mode, signed in: Record a tip for this job. Absent, the action is not offered. */
    onRecordTip?: (scope: { vehicle: string | null; job: string }) => void;
  } = $props();

  let docs = $state<DocSummary[]>([]);
  let loadFailed = $state(false);
  // The home and system screens' vehicle filter starts at the session's vehicle and is its own after.
  let filter = $state<string | null>(untrack(() => session.get().vehicle));
  const vehicles = $derived([...new Set(docs.map((d) => d.vehicle).filter((v) => !isAll(v)))]);

  async function load() {
    loadFailed = false;
    try {
      docs = (await api.docs()).documents;
    } catch {
      loadFailed = true;
    }
  }
  onMount(() => void load());
</script>

<div class="docs">
  {#if view.kind === "home"}
    {#if loadFailed}
      <TooLoud tone="outage" title="Couldn't load the documents." body="Check that ShopTalk is running, then try again." onRetry={load} />
    {/if}
    <DocsHome
      {docs}
      {vehicles}
      {filter}
      onFilter={(v) => (filter = v)}
      onSearch={(q) => onView({ kind: "search", q, vehicle: filter })}
      onOpenSystem={(system) => onView({ kind: "system", system })}
      onOpenContacts={() => onView({ kind: "contacts" })}
    />
  {:else if view.kind === "system"}
    {#key view.system}
      <SystemList
        {api}
        system={view.system}
        {docs}
        vehicle={filter}
        onBack={() => onView({ kind: "home" })}
        onOpenDoc={(doc) => onView({ kind: "outline", doc })}
        {onOpenBoard}
      />
    {/key}
  {:else if view.kind === "contacts"}
    <ContactsView {api} {vehicles} {filter} onFilter={(v) => (filter = v)} onBack={() => onView({ kind: "home" })} />
  {:else if view.kind === "outline"}
    {#key view.doc}
      <DocOutline
        {api}
        docId={view.doc}
        onBack={(system) => onView(system ? { kind: "system", system } : { kind: "home" })}
        onOpenSection={(chunk) => onView({ kind: "passage", doc: view.kind === "outline" ? view.doc : "", chunk })}
        onAsk={(d) => {
          askAbout(session, d);
          onGoAsk();
        }}
        onPost={(d) =>
          onPostToBoard({ question: "", vehicle: handoffVehicle(d.vehicle, session.get().vehicle), job: d.doc })}
        onTip={onRecordTip ? (d) => onRecordTip?.({ vehicle: tipVehicle(d.vehicle, null), job: d.doc }) : undefined}
      />
    {/key}
  {:else if view.kind === "passage"}
    {#key view.chunk}
      <PassageView
        {api}
        docId={view.doc}
        chunk={view.chunk}
        highlight={view.highlight}
        onBack={() => onView({ kind: "outline", doc: view.kind === "passage" ? view.doc : "" })}
        onOpenDoc={() => onView({ kind: "outline", doc: view.kind === "passage" ? view.doc : "" })}
      />
    {/key}
  {:else}
    <SearchView
      {api}
      q={view.q}
      vehicle={view.vehicle}
      {docs}
      onBack={() => onView({ kind: "home" })}
      onSearch={(q, vehicle) => onView({ kind: "search", q, vehicle })}
      onOpenHit={(h) => onView({ kind: "passage", doc: h.doc, chunk: h.chunk_id })}
    />
  {/if}
</div>

<style>
  .docs { display: flex; flex-direction: column; gap: var(--space-3); }
</style>
