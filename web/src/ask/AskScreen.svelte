<script lang="ts">
  import { onDestroy, onMount, untrack } from "svelte";
  import type { Api } from "../lib/api";
  import { Operation, type InputMode, type OperationRecorder, type SavedQuestion } from "../lib/operation";
  import type { Session } from "../lib/session";
  import type { Highlight } from "../docs/docs";
  import type { AskResponse, Mode, Post } from "../lib/types";
  import { ICON } from "../app/icons";
  import { stageName, stageTone } from "../app/flow";
  import AnswerView from "./AnswerView.svelte";
  import MissCard from "./MissCard.svelte";
  import PushToTalk from "./PushToTalk.svelte";
  import TooLoud from "./TooLoud.svelte";
  import TrackCard from "./TrackCard.svelte";
  import { answerState, heroValue, type Shown } from "./answer";

  // The Ask feed: earlier questions as compact cards, the newest one expanded at the bottom, and the
  // hold-to-ask dock under it. The header and the tabs live in the app shell (Shell.svelte).
  type AskApi = Pick<Api, "mode" | "vocabulary" | "script" | "ask" | "transcribe" | "cancel" | "post">;

  let {
    api,
    recorder,
    session,
    active = true,
    now,
    uuid,
    myPosts = [],
    meId = null,
    sending = null,
    isNew = () => false,
    onSend,
    onTrack,
    onBrowseDocs,
    onOpenPassage,
  }: {
    api: AskApi;
    recorder: OperationRecorder;
    session: Session;
    /** False while another tab is shown: a recording in progress is abandoned. */
    active?: boolean;
    now?: () => number;
    uuid?: () => string;
    /** The signed-in person's own posts, for the stage of each question they sent. */
    myPosts?: Post[];
    meId?: string | null;
    /** The Ask request id of a question being sent to the shop right now. */
    sending?: string | null;
    /** Whether a sent question has a reply the person hasn't opened yet. */
    isNew?: (post: Post) => boolean;
    /** Send a question the documents don't cover to the shop (the shell signs the person in first). */
    onSend?: (q: SavedQuestion, response: AskResponse, text: string) => void;
    /** Open a sent question's tracker. */
    onTrack?: (postId: number) => void;
    onBrowseDocs?: (q: SavedQuestion) => void;
    /** A source link or candidate: the chunk, and the citations to mark when the answer carries them. */
    onOpenPassage?: (chunkId: string, highlight?: Highlight) => void;
  } = $props();

  // The session object is fixed for the screen's lifetime; its state is followed by subscription.
  let s = $state(untrack(() => session.get()));
  $effect.pre(() => session.subscribe((v) => (s = v)));
  let pilot = $state<Mode | null>(null);
  let loadFailed = $state(false);
  let parts = $state<string[]>([]);
  let lines = $state<string[]>([]);
  let draft = $state("");
  // Answers whose miss card was cancelled (kept to yourself), by Ask request id.
  let dismissed = $state<Set<string>>(new Set());
  // The wording a question was sent with, by Ask request id, so Undo brings back the edited text.
  let edits = $state<Record<string, string>>({});

  const ANSWERED = new Set(["PASS", "RERUN_PASS", "QUOTED"]);
  const op = new Operation({
    api: {
      ask: (r) => api.ask(r),
      transcribe: (id, wav) => api.transcribe(id, wav),
      cancel: (id) => api.cancel(id),
    },
    recorder: {
      start: (onLimit, onLevel) => recorder.start(onLimit, onLevel),
      stop: () => recorder.stop(),
      discard: () => recorder.discard(),
    },
    context: () => ({ vehicle: session.get().vehicle, job: session.get().job }),
    // Until the mode is known nothing can be sent (inputs are disabled); in session mode only the
    // catalog lines pass the on-device check.
    script: () => (pilot === "team" ? null : lines),
    onAnswer: (q, r) => {
      session.addHistory(q, r);
      const src = r.sources[0];
      if (src && ANSWERED.has(r.verdict) && !r.cancelled) session.setJob(src.document, src.vehicle);
    },
    uuid: () => (uuid ? uuid() : crypto.randomUUID()),
    now: () => (now ? now() : performance.now()),
  });
  let o = $state(op.get());

  const unsubscribe = op.subscribe((v) => (o = v));

  async function load() {
    loadFailed = false;
    try {
      const m = (await api.mode()).mode;
      if (m === "session") lines = (await api.script()).questions.map((l) => l.text);
      pilot = m;
    } catch {
      loadFailed = true;
      return;
    }
    api.vocabulary().then((v) => (parts = v.parts), () => {});
  }

  function stopRecording() {
    const p = op.get().phase;
    if (p === "requesting" || p === "recording") op.cancel(false);
  }
  function onVisibility() {
    if (document.visibilityState === "hidden") stopRecording();
  }
  // Leaving for another tab abandons a recording (the mic is shared with the board), but a question
  // already being transcribed or asked keeps going and its answer is here on return.
  $effect(() => {
    if (!active) untrack(stopRecording);
  });

  onMount(() => {
    void load();
    document.addEventListener("visibilitychange", onVisibility);
  });
  onDestroy(() => {
    document.removeEventListener("visibilitychange", onVisibility);
    unsubscribe();
    op.dispose();
  });

  const VOICE_ONLY = new Set(["too_loud", "voice_problem", "not_in_script"]);
  // Switching input abandons only a recording in progress; a question already being transcribed
  // or asked keeps going and its answer shows in either mode.
  function setMode(m: InputMode) {
    const p = op.get().phase;
    if (p === "requesting" || p === "recording") op.cancel(false);
    const out = op.get().outcome;
    if (out && VOICE_ONLY.has(out.kind)) op.dismiss();
    session.setMode(m);
  }

  // A source link opens the passage with this answer's citations, so the cited span can be marked.
  function openPassage(chunkId: string) {
    const r = o.outcome?.kind === "answer" ? o.outcome.response : null;
    const src = r?.sources.find((x) => x.chunk_id === chunkId);
    const cites = r?.citations.filter((c) => c.source_id === chunkId) ?? [];
    onOpenPassage?.(chunkId, src && cites.length ? { offset: src.citation_offset, citations: cites } : undefined);
  }

  function send() {
    op.ask(draft);
    if (op.get().phase === "asking") draft = "";
  }

  // A chooser pick scopes this one question; the next question is matched afresh.
  function reask(q: SavedQuestion) {
    op.askWith({ ...q, context: { ...q.context, job: session.get().job } });
  }

  // Up to four part names from the documents, narrowed by the word being typed.
  const partial = $derived(/\S$/.test(draft) ? (draft.split(/\s+/).pop() ?? "").toLowerCase() : "");
  const suggestions = $derived.by(() => {
    const used = new Set(draft.toLowerCase().split(/\s+/));
    const pool = partial ? parts.filter((p) => p.startsWith(partial) && p !== partial) : parts.filter((p) => !used.has(p));
    return pool.slice(0, 4);
  });
  function complete(part: string) {
    draft = draft.slice(0, draft.length - partial.length) + part + " ";
  }

  const ready = $derived(pilot !== null);
  const idle = $derived(o.phase === "idle");
  const PROBLEMS = {
    denied: { tone: "plain", title: "The microphone is blocked.", body: "Allow it for this page in the browser, or type your question." },
    microphone: { tone: "plain", title: "Couldn't open the microphone.", body: "Check that one is connected, or type your question." },
    unavailable: { tone: "outage", title: "Voice isn't set up on this computer yet.", body: "Type your question instead." },
    network: { tone: "outage", title: "Couldn't reach ShopTalk on this computer.", body: "Check that it's running, then try again." },
    busy: { tone: "plain", title: "ShopTalk is still finishing another question.", body: "Try again in a moment." },
    failed: { tone: "outage", title: "Voice didn't work that time.", body: "Try again, or type your question." },
  } as const;

  // --- the feed ------------------------------------------------------------------------------
  // Oldest first, so the newest sits just above the dock. While idle, the newest answer (the one on
  // screen, or else the last one in history) is expanded; everything else is a compact card.
  const oldestFirst = $derived([...s.history].reverse());
  const shown = $derived.by((): Shown | null => {
    if (!idle) return null;
    if (o.outcome?.kind === "answer" || o.outcome?.kind === "failed") return o.outcome;
    if (o.outcome) return null;
    const last = s.history[0];
    return last ? { kind: "answer", question: last.question, response: last.response } : null;
  });
  const shownId = $derived(shown?.kind === "answer" ? shown.response.request_id : null);
  const compact = $derived(oldestFirst.filter((e) => e.response.request_id !== shownId));
  const postById = $derived(new Map(myPosts.map((p) => [p.id, p])));

  /** The post a stored answer points at: one this person sent, or the identical one already there. */
  function pointer(e: { response: AskResponse; posted: { post_id: number; status: Post["status"] } | null }) {
    if (e.posted) return e.posted;
    const b = e.response.board;
    return b?.identical ? b : null;
  }
  const missed = (r: AskResponse) => r.verdict === "NONE" && !r.cancelled && r.candidates.length === 0;

  let scroller = $state<HTMLDivElement | undefined>();
  $effect(() => {
    void s.history.length;
    void o.phase;
    void o.outcome;
    void dismissed;
    queueMicrotask(() => scroller && (scroller.scrollTop = scroller.scrollHeight));
  });
  /** A chip reached by Tab scrolls fully into its row (Chrome leaves a half-visible one where it is). */
  const reveal = (e: FocusEvent) => (e.currentTarget as HTMLElement).scrollIntoView?.({ block: "nearest", inline: "nearest" });
</script>

<div class="ask">
  <div class="scroll" bind:this={scroller} aria-live="polite">
    <div class="feed">
      {#if pilot === "session"}
        <p class="pilot">Pilot session, scripted</p>
      {/if}
      {#each compact as e (e.id)}
        {@const ptr = pointer({ response: e.response, posted: s.posted[e.response.request_id] ?? e.posted })}
        {@const post = ptr ? postById.get(ptr.post_id) : undefined}
        {@const st = answerState({ kind: "answer", question: e.question, response: e.response })}
        {#if ptr}
          {@const status = post?.status ?? ptr.status}
          <button type="button" class="card" onclick={() => onTrack?.(ptr.post_id)}>
            <div class="body">
              <div class="q st-user-text">{post?.question ?? e.question.text}</div>
              <div class="status"><span class="dot {stageTone(status)}"></span>{stageName(status)}</div>
            </div>
            {#if post && isNew(post)}<span class="tag">New</span>{:else}{@html ICON.chev}{/if}
          </button>
        {:else}
          {@const hero = heroValue(e.response)}
          <div class="card">
            <div class="body">
              <div class="q st-user-text">{e.question.text}</div>
              <div class="status">
                {#if st === "error"}<span class="dot"></span>Didn't finish
                {:else if st === "none" || st === "none_board"}<span class="dot"></span>Not in the manuals. Not sent.
                {:else if st === "chooser"}<span class="dot"></span>Needed a choice
                {:else}<span class="dot ok"></span>From the manual{/if}
              </div>
            </div>
            {#if hero}<div class="val">{hero.number} <span>{hero.unit}</span></div>{/if}
          </div>
        {/if}
      {/each}

      {#if loadFailed}
        <TooLoud tone="outage" title="Couldn't reach ShopTalk on this computer." body="Check that it's running, then try again." onRetry={load} />
      {:else if o.phase === "requesting"}
        <p class="thinking">Opening the microphone…</p>
      {:else if o.phase === "recording"}
        <p class="thinking"><b>Listening</b></p>
      {:else if o.phase === "stopping" || o.phase === "transcribing"}
        <p class="thinking">Writing down what you said…</p>
      {:else if o.phase === "asking" && o.asking}
        <div class="thinking"><span class="st-user-text">You asked <b>"{o.asking.text}"</b></span><span>Checking your shop's manuals…</span></div>
      {:else if shown}
        {@const r = shown.kind === "answer" ? shown.response : null}
        {@const ptr = r ? pointer({ response: r, posted: s.posted[r.request_id] ?? null }) : null}
        {#if r && ptr}
          {@const post = postById.get(ptr.post_id)}
          <TrackCard {api} postId={ptr.post_id} question={post?.question ?? shown.question.text} status={post?.status ?? ptr.status} answerCount={post?.answer_count ?? 0} {meId} onOpen={(id) => onTrack?.(id)} />
        {:else if r && missed(r)}
          {#key r.request_id}
          <MissCard
            text={edits[r.request_id] ?? shown.question.text}
            editable={pilot === "team"}
            dismissed={dismissed.has(r.request_id)}
            busy={sending === r.request_id}
            related={r.board && !r.board.identical ? r.board : null}
            onSend={(text) => {
              edits = { ...edits, [r.request_id]: text };
              onSend?.(shown.question, r, text);
            }}
            onDismiss={() => (dismissed = new Set([...dismissed, r.request_id]))}
            onReopen={() => (dismissed = new Set([...dismissed].filter((x) => x !== r.request_id)))}
            onOpenRelated={(id) => onTrack?.(id)}
            onBrowseDocs={onBrowseDocs ? () => onBrowseDocs(shown.question) : undefined}
          />
          {/key}
        {:else}
          <AnswerView
            outcome={shown}
            pilot={pilot ?? "team"}
            onAskAgain={() => op.retry()}
            onDone={() => op.dismiss()}
            onReask={reask}
            onChooseLine={() => setMode("type")}
            onOpenPassage={openPassage}
          />
        {/if}
      {:else if o.outcome?.kind === "too_loud"}
        <TooLoud onType={() => setMode("type")} onRetry={() => op.dismiss()} />
      {:else if o.outcome?.kind === "not_in_script" && o.outcome.via === "voice"}
        <TooLoud title="Say the scripted line again" body="That wasn't one of the scripted lines." onType={() => setMode("type")} onRetry={() => op.dismiss()} />
      {:else if o.outcome?.kind === "not_in_script"}
        <TooLoud tone="plain" title="Choose a scripted line" body="Only the scripted lines below can be asked in this session." />
      {:else if o.outcome?.kind === "voice_problem"}
        {@const p = PROBLEMS[o.outcome.reason]}
        <TooLoud tone={p.tone} title={p.title} body={p.body} onType={() => setMode("type")} onRetry={() => op.dismiss()} />
      {:else if s.history.length === 0}
        <div class="guide">
          <h2>What do you need to know?</h2>
          <p>{s.mode === "voice" ? "Hold the button and ask out loud. Let go when you're done." : pilot === "session" ? "Choose one of the scripted lines below." : "Type the part or job, like rear caliper bracket torque."}</p>
          <p>ShopTalk answers from your shop's manuals, or tells you it can't.</p>
        </div>
      {/if}
    </div>
  </div>

  <footer class="dock">
    {#if !idle}
      <button type="button" class="linkbtn muted" onclick={() => op.cancel(true)}>Cancel</button>
    {/if}
    {#if s.mode === "voice"}
      <PushToTalk
        phase={o.phase}
        latched={o.latched}
        level={o.level}
        disabled={!ready}
        onPress={() => op.press()}
        onRelease={() => op.release()}
        onCancel={() => op.pointerCancel()}
        onLost={() => op.captureLost()}
      />
      <button type="button" class="linkbtn" onclick={() => setMode("type")}>Type instead</button>
    {:else}
      <form
        class="typerow"
        onsubmit={(e) => {
          e.preventDefault();
          send();
        }}
      >
        <!-- svelte-ignore a11y_autofocus -->
        <input type="text" aria-label="Question" placeholder={pilot === "session" ? "Choose a scripted line below" : "Type your question"} autocomplete="off" autofocus bind:value={draft} />
        <button class="send" type="submit" aria-label="Send" disabled={!ready || !idle}>{@html ICON.send}</button>
      </form>
      {#if pilot === "session"}
        <div class="lines" role="group" aria-label="Scripted lines">
          {#each lines as line (line)}
            <button type="button" class="chip" class:on={draft === line} onclick={() => (draft = line)}>{line}</button>
          {/each}
        </div>
      {:else if suggestions.length}
        <div class="chips" role="group" aria-label="Part names">
          {#each suggestions as part (part)}
            <button type="button" class="chip" onfocus={reveal} onclick={() => complete(part)}>{part}</button>
          {/each}
        </div>
      {/if}
      <button type="button" class="linkbtn" onclick={() => setMode("voice")}>Talk instead</button>
    {/if}
  </footer>
</div>

<style>
  .ask { display: flex; flex-direction: column; flex: 1; min-height: 0; }
  .scroll { flex: 1; overflow-y: auto; overflow-x: hidden; display: flex; flex-direction: column; min-height: 0; }
  .scroll::-webkit-scrollbar { width: 0; }
  .feed { margin-top: auto; display: flex; flex-direction: column; gap: 10px; padding: 4px 16px 14px; }
  .pilot { margin: 0; font: 700 10px/1.3 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; color: var(--ink-faint); }
  .card { display: flex; align-items: center; gap: 12px; padding: 12px 14px; border-radius: 14px; background: var(--surface); border: 1px solid var(--line); text-align: left; width: 100%; color: var(--ink); }
  button.card { cursor: pointer; }
  button.card:hover { border-color: var(--line-strong); }
  .card .body { display: flex; flex-direction: column; gap: 4px; flex: 1; min-width: 0; }
  .card .q { font: 600 14px/1.35 var(--font-sans); color: var(--ink); }
  .status { display: flex; align-items: center; gap: 6px; font: 500 12px/1.3 var(--font-sans); color: var(--ink-muted); }
  .dot { width: 6px; height: 6px; border-radius: 50%; flex: none; background: var(--ink-faint); }
  .dot.ok { background: var(--ok); }
  .dot.sig { background: var(--signal); }
  .val { flex: none; font: 800 22px/1 var(--font-sans); letter-spacing: -0.02em; color: var(--signal); font-variant-numeric: tabular-nums; }
  .val span { font-size: 12px; letter-spacing: 0; }
  .card :global(.chev) { flex: none; color: var(--ink-faint); }
  .tag { flex: none; padding: 4px 8px; border-radius: 6px; font: 800 10px/1.3 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; background: var(--signal); color: var(--on-signal); }
  .thinking { margin: 0; font: 400 15px/1.4 var(--font-sans); color: var(--ink-muted); padding: 12px 4px 0; display: flex; flex-direction: column; gap: 6px; }
  .thinking b { color: var(--ink); font-weight: 600; }
  .guide { display: flex; flex-direction: column; gap: 8px; padding: 12px 4px 0; }
  .guide h2 { margin: 0; font: 800 24px/1.2 var(--font-sans); letter-spacing: -0.02em; color: var(--ink); }
  .guide p { margin: 0; font: 400 14px/1.45 var(--font-sans); color: var(--ink-muted); }
  .dock { flex: none; display: flex; flex-direction: column; gap: 8px; padding: 0 16px 12px; }
  .dock :global(.st-ptt) { flex-direction: row; gap: 10px; height: 64px; border-radius: 18px; font-size: 17px; letter-spacing: .02em; }
  .dock :global(.st-ptt small) { display: none; }
  .linkbtn { align-self: center; background: none; border: 0; min-height: 32px; font: 600 12px/1 var(--font-sans); color: var(--signal); cursor: pointer; }
  .linkbtn.muted { color: var(--ink-muted); }
  .typerow { display: flex; gap: 8px; }
  .typerow input { flex: 1; min-width: 0; min-height: 50px; border-radius: 12px; border: 2px solid var(--signal); background: var(--surface); color: var(--ink); font: 400 15px var(--font-sans); padding: 0 14px; }
  .typerow input:focus-visible { outline: none; }
  .typerow input::placeholder { color: var(--ink-faint); }
  .send { width: 50px; flex: none; border-radius: 12px; border: 0; background: var(--signal); color: var(--on-signal); display: grid; place-items: center; cursor: pointer; }
  .send:disabled { opacity: .45; cursor: default; }
  .chips { display: flex; gap: 6px; overflow-x: auto; overflow-y: hidden; scrollbar-width: none; }
  .chips::-webkit-scrollbar { display: none; }
  .lines { display: flex; flex-direction: column; gap: 6px; }
  .chip { flex: none; white-space: nowrap; min-height: 32px; padding: 0 12px; border-radius: 999px; border: 1px solid var(--line); background: var(--surface-raised); color: var(--ink-muted); font: 400 12px var(--font-sans); cursor: pointer; }
  .lines .chip { white-space: normal; text-align: left; border-radius: 10px; min-height: 40px; }
  .chip.on { background: var(--signal); border-color: var(--signal); color: var(--on-signal); font-weight: 700; }
</style>
