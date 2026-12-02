<script lang="ts">
  // Share a tip: knowledge captured before anyone has to ask. Hold to say it (transcribed into the
  // field, never sent by itself) or type it, say which vehicle it's for (or every vehicle) and,
  // if it's about one job, which. Save puts it in front of a lead; only their approval puts it in
  // Docs. No model sees a tip: it is stored on the shop's own computer.
  import { onDestroy, onMount, untrack } from "svelte";
  import { ApiError, type Api } from "../lib/api";
  import type { OperationRecorder } from "../lib/operation";
  import type { DocSummary, Post } from "../lib/types";
  import { boardVoice, hiddenStopsRecording, voiceNotice } from "../board/board";
  import Sheet from "./Sheet.svelte";
  import { ICON } from "./icons";

  const ALL = "All vehicles";

  let {
    api,
    recorder,
    docs,
    vehicle = null,
    now,
    uuid,
    onSaved,
    onCancel,
    onSignedOut,
  }: {
    api: Pick<Api, "createTip" | "transcribe" | "cancel" | "vehicles">;
    recorder: OperationRecorder;
    docs: DocSummary[];
    /** The vehicle Ask is on, offered first. */
    vehicle?: string | null;
    now?: () => number;
    uuid?: () => string;
    onSaved: (post: Post) => void;
    onCancel: () => void;
    onSignedOut: () => void;
  } = $props();

  const uid = () => (uuid ? uuid() : crypto.randomUUID());
  let draft = $state("");
  let vehicles = $state<string[]>([]);
  /** The chosen vehicle, ALL for every vehicle, or null until one is chosen. */
  let chosen = $state<string | null>(untrack(() => vehicle));
  let job = $state("");
  let problem = $state<string | null>(null);
  let busy = $state(false);

  const op = boardVoice({
    api: { transcribe: (id, wav) => api.transcribe(id, wav), cancel: (id) => api.cancel(id) },
    recorder: untrack(() => recorder),
    script: () => null,
    deliver: (text) => (draft = draft.trim() ? `${draft.trim()} ${text}` : text),
    uuid: uid,
    now: () => (now ? now() : performance.now()),
  });
  let o = $state(op.get());
  const off = op.subscribe((v) => (o = v));
  const onVisibility = () => hiddenStopsRecording(op);
  onMount(() => {
    api.vehicles().then((v) => (vehicles = v.vehicles), () => {});
    document.addEventListener("visibilitychange", onVisibility);
  });
  onDestroy(() => {
    document.removeEventListener("visibilitychange", onVisibility);
    off();
    op.dispose();
  });

  const live = $derived(o.phase === "recording");
  const working = $derived(o.phase === "stopping" || o.phase === "transcribing");
  const notice = $derived(voiceNotice(o.outcome));
  const isKey = (e: KeyboardEvent) => e.key === " " || e.key === "Enter";

  // Jobs that fit the chosen vehicle: the shop's own documents for it or for every vehicle.
  const jobs = $derived(
    chosen === null
      ? []
      : docs
          .filter((d) => d.synthetic && (d.vehicle === "all vehicles" || (chosen !== ALL && d.vehicle === chosen)))
          .sort((a, b) => a.title.localeCompare(b.title)),
  );
  $effect(() => {
    if (job && !jobs.some((d) => d.doc === job)) job = "";
  });

  const ready = $derived(!!draft.trim() && chosen !== null && !busy && !live && !working);
  const reveal = (e: FocusEvent) => (e.currentTarget as HTMLElement).scrollIntoView?.({ block: "nearest", inline: "nearest" });

  // One key per draft: a retry of the same draft never saves it twice; a changed draft is new.
  let key = "";
  let keyFor = "";
  async function save() {
    const text = draft.trim();
    if (!ready || chosen === null) return;
    const scope = { vehicle: chosen === ALL ? null : chosen, job: job || null };
    const sig = JSON.stringify([text, scope]);
    if (sig !== keyFor) [key, keyFor] = [uid(), sig];
    busy = true;
    problem = null;
    try {
      onSaved(await api.createTip({ text, ...scope, system: null, idempotency_key: key }));
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) onSignedOut();
      else problem = e instanceof ApiError && e.detail === "not_in_script"
        ? "Tips aren't part of a scripted session."
        : "Couldn't save your tip. Try again.";
    } finally {
      busy = false;
    }
  }
</script>

<Sheet label="Share a tip" back="Cancel" onBack={onCancel}>
  <span class="eyebrow">Share a tip</span>
  <h2 class="stitle">What should the next person know?</h2>
  <p class="detail">Say it like you'd tell a new hire. A lead checks it before it goes in Docs.</p>
  <button
    type="button"
    class="rec"
    class:live
    disabled={working}
    onpointerdown={(e) => {
      if (e.button !== 0) return;
      e.preventDefault();
      try {
        e.currentTarget.setPointerCapture?.(e.pointerId);
      } catch {
        /* no capture for this pointer */
      }
      op.press();
    }}
    onpointerup={() => op.release()}
    onpointercancel={() => op.pointerCancel()}
    onlostpointercapture={() => op.captureLost()}
    onkeydown={(e) => {
      if (!isKey(e)) return;
      e.preventDefault();
      if (!e.repeat) op.press();
    }}
    onkeyup={(e) => {
      if (!isKey(e)) return;
      e.preventDefault();
      op.release();
    }}
    oncontextmenu={(e) => e.preventDefault()}
  >
    {#if live}
      <span class="meter" aria-hidden="true">{#each [0, 1, 2, 3, 4, 5, 6] as i (i)}<i style="animation-delay:{i * 0.09}s"></i>{/each}</span>
      {o.latched ? "Recording. Tap when done." : "Listening. Let go when done."}
    {:else if working}
      Writing down what you said…
    {:else}
      {@html ICON.mic}Hold to say your tip
    {/if}
  </button>
  {#if notice}
    <p class="note" role="status"><b>{notice.title}</b> {notice.body}</p>
  {/if}
  <textarea class="st-user-text" placeholder="Or type your tip" aria-label="Your tip" bind:value={draft}></textarea>

  <span class="lbl" id="tip-vehicle">Which vehicle is it for?</span>
  <div class="chips" role="group" aria-labelledby="tip-vehicle">
    {#each [...vehicles, ALL] as v (v)}
      <button type="button" class="chip" class:on={chosen === v} aria-pressed={chosen === v} onfocus={reveal} onclick={() => (chosen = v)}>{v}</button>
    {/each}
  </div>
  {#if chosen !== null && jobs.length}
    <label class="sel">Which job? (optional)
      <select bind:value={job}>
        <option value="">Not one job</option>
        {#each jobs as d (d.doc)}<option value={d.doc}>{d.title}</option>{/each}
      </select>
    </label>
  {/if}
  {#if problem}<p class="problem" role="alert">{problem}</p>{/if}
  {#snippet foot()}
    <button type="button" class="btn ok" disabled={!ready} onclick={save}>{busy ? "Saving…" : "Save tip"}</button>
  {/snippet}
</Sheet>

<style>
  .eyebrow { font: 800 10px/1.2 var(--font-sans); letter-spacing: .1em; text-transform: uppercase; color: var(--ok); }
  .stitle { margin: 0; font: 800 26px/1.2 var(--font-sans); letter-spacing: -0.02em; color: var(--ink); text-wrap: balance; }
  .detail { margin: 0; font: 400 13px/1.45 var(--font-sans); color: var(--ink-muted); }
  .rec { display: flex; align-items: center; justify-content: center; gap: 10px; min-height: 56px; border-radius: 14px; border: 0; background: var(--ok); color: #0f2216; font: 800 15px/1 var(--font-sans); touch-action: none; user-select: none; -webkit-user-select: none; cursor: pointer; }
  .rec.live { background: var(--caution); color: var(--on-signal); }
  .rec:disabled { opacity: .7; cursor: default; }
  .meter { display: flex; gap: 3px; align-items: center; height: 22px; }
  .meter i { width: 4px; border-radius: 2px; background: currentColor; animation: bar .7s ease-in-out infinite alternate; }
  @keyframes bar { from { height: 5px; } to { height: 22px; } }
  textarea { width: 100%; min-height: 120px; resize: vertical; border-radius: 12px; border: 2px solid var(--ok); background: var(--surface); color: var(--ink); font: 400 16px/1.5 var(--font-sans); padding: 12px 14px; }
  textarea::placeholder { color: var(--ink-faint); }
  textarea:focus-visible { outline: none; }
  .lbl { font: 700 12px/1.3 var(--font-sans); color: var(--ink); }
  .chips { display: flex; gap: 6px; overflow-x: auto; overflow-y: hidden; scrollbar-width: none; }
  .chips::-webkit-scrollbar { display: none; }
  .chip { flex: none; white-space: nowrap; min-height: 36px; padding: 0 12px; border-radius: 999px; border: 1px solid var(--line); background: var(--surface-raised); color: var(--ink-muted); font: 400 13px var(--font-sans); cursor: pointer; }
  .chip.on { background: var(--ok); border-color: var(--ok); color: #0f2216; font-weight: 700; }
  .sel { display: flex; flex-direction: column; gap: 6px; font: 700 12px/1.3 var(--font-sans); color: var(--ink); }
  .sel select { min-height: 44px; border-radius: 10px; border: 1px solid var(--line-strong); background: var(--surface); color: var(--ink); font: 400 15px var(--font-sans); padding: 0 10px; }
  .note, .problem { margin: 0; font: 400 13px/1.4 var(--font-sans); color: var(--ink); }
  .problem { color: var(--caution); }
  .btn { display: flex; align-items: center; justify-content: center; min-height: 50px; border-radius: 12px; border: 0; font: 700 14px/1 var(--font-sans); width: 100%; cursor: pointer; }
  .btn.ok { background: var(--ok); color: #0f2216; }
  .btn:disabled { opacity: .45; cursor: default; }
  @media (prefers-reduced-motion: reduce) { .meter i { animation: none; height: 14px; } }
</style>
