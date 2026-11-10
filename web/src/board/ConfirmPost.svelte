<script lang="ts">
  // Confirm before posting: the question exactly as heard or typed (editable, or re-said), the
  // removable vehicle and job tags, and who is posting. No severity, no search claim and no anonymous
  // option: the server sets severity at post time. Each draft revision gets its own idempotency key,
  // so a retry of the same draft can't post twice and an edited draft is a new post.
  // A tip draft (`draft.kind === "tip"`) is the same screen as Record a tip: the worker's own
  // knowledge, saved with no severity call, and kept by the shell while another tab is open.
  import { onDestroy, onMount, untrack } from "svelte";
  import { ApiError, type Api } from "../lib/api";
  import type { OperationRecorder } from "../lib/operation";
  import type { DocSummary, Employee, Mode, Post, ScriptLine } from "../lib/types";
  import TooLoud from "../ask/TooLoud.svelte";
  import MicButton from "./MicButton.svelte";
  import { BUSY, OFF_SCRIPT, boardVoice, docTitle, hiddenStopsRecording, roleName, scriptedLine, voiceNotice, type Draft, type TipKeeper } from "./board";

  let {
    api,
    recorder,
    employee,
    draft,
    docs,
    pilot,
    lines,
    uuid,
    now,
    onCancel,
    onPosted,
    onCommitted,
    onSignedOut,
    keeper,
  }: {
    api: Pick<Api, "createPost" | "createTip" | "transcribe" | "cancel">;
    recorder: OperationRecorder;
    employee: Employee;
    draft: Draft;
    docs: DocSummary[];
    /** Null until the mode is known; nothing can be posted before then. */
    pilot: Mode | null;
    /** Session mode: the catalog's board questions, with their approved variants. */
    lines: readonly ScriptLine[];
    uuid?: () => string;
    now?: () => number;
    onCancel: () => void;
    /** UI: show the Posted screen. Skipped once this screen has gone (Cancel, Switch person). */
    onPosted: (post: Post) => void;
    /** The post was made, from `draft` (the draft as this screen got it). Called even after this
     * screen has gone: the write happened, so the answer it came from can point at it. */
    onCommitted?: (post: Post, draft: Draft) => void;
    /** A write was refused as signed out, for `who` (the person it was sent as). */
    onSignedOut?: (who: Employee) => void;
    /** Tips only: where an unsent tip is kept while this screen is off (another tab). */
    keeper?: TipKeeper;
  } = $props();

  const start = untrack(() => draft);
  const tip = start.kind === "tip";
  const noun = tip ? "tip" : "question";
  const kept = tip ? (untrack(() => keeper)?.get() ?? null) : null;
  const resume = kept !== null && kept.draft === start ? kept : null;
  let destroyed = false;
  let text = $state(resume ? resume.text : start.question);
  let vehicle = $state(resume ? resume.vehicle : start.vehicle);
  let job = $state(resume ? resume.job : start.job);
  let posting = $state(false);
  let problem = $state<{ tone: "plain" | "outage"; title: string; body: string } | null>(null);
  let offScript = $state(false);

  const newKey = () => (uuid ? uuid() : crypto.randomUUID());
  let key: string | null = resume ? resume.key : null;
  let keyFor = resume ? resume.keyFor : "";
  const keep = () => {
    if (tip && !destroyed) keeper?.set({ draft: start, text, vehicle, job, key, keyFor });
  };
  // Every edit of a tip is kept, so leaving for another tab and coming back loses nothing.
  $effect(() => {
    void [text, vehicle, job];
    untrack(keep);
  });

  // Tips are free text and team mode only: never checked against the session script.
  const script = () => (pilot === "session" && !tip ? lines : null);
  const op = boardVoice({
    api: { transcribe: (id, wav) => api.transcribe(id, wav), cancel: (id) => api.cancel(id) },
    recorder: {
      start: (onLimit, onLevel) => recorder.start(onLimit, onLevel),
      stop: () => recorder.stop(),
      discard: () => recorder.discard(),
    },
    script,
    deliver: (t) => {
      text = t;
      offScript = false;
      problem = null;
    },
    uuid: () => newKey(),
    now: () => (now ? now() : performance.now()),
  });
  let o = $state(op.get());
  const unsubscribe = op.subscribe((v) => (o = v));
  const onVisibility = () => hiddenStopsRecording(op);
  onMount(() => document.addEventListener("visibilitychange", onVisibility));
  onDestroy(() => {
    destroyed = true;
    document.removeEventListener("visibilitychange", onVisibility);
    unsubscribe();
    op.dispose();
  });
  const notice = $derived(voiceNotice(o.outcome));

  async function post() {
    if (posting || pilot === null || o.phase !== "idle") return;
    const question = text.trim();
    if (!question) return;
    let sent = question;
    if (pilot === "session" && !tip) {
      const line = scriptedLine(question, lines);
      if (line === null) {
        offScript = true;
        return;
      }
      sent = line;
    }
    offScript = false;
    problem = null;
    const revision = JSON.stringify([tip ? "tip" : "question", sent, vehicle, job]);
    if (key === null || revision !== keyFor) {
      key = newKey();
      keyFor = revision;
      keep();
    }
    posting = true;
    const who = employee; // sent as this person, whoever is signed in when it settles
    try {
      const created = tip
        ? await api.createTip({ text: sent, vehicle, job, idempotency_key: key })
        : await api.createPost({ question: sent, vehicle, job, idempotency_key: key });
      onCommitted?.(created, start);
      if (!destroyed) onPosted(created);
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) return onSignedOut?.(who);
      if (destroyed) return;
      if (tip && e instanceof ApiError && e.detail === "not_in_script") {
        problem = { tone: "plain", title: "Tips are off in a pilot session.", body: "" };
      } else if (e instanceof ApiError && e.detail === "not_in_script") offScript = true;
      else if (e instanceof ApiError && e.code === "busy") problem = { tone: "plain", title: BUSY, body: "" };
      else if (e instanceof ApiError && e.status === 409) {
        key = null; // this key belongs to another draft; the next Post gets a fresh one
        keep();
        problem = { tone: "plain", title: "That draft changed.", body: tip ? "Save again to send this version." : "Post again to send this version." };
      } else if (e instanceof ApiError && e.status === 0) {
        problem = { tone: "outage", title: "Couldn't reach ShopTalk on this computer.", body: `Your ${noun} is kept. Try again.` };
      } else problem = { tone: "outage", title: tip ? "Couldn't save that." : "Couldn't post that.", body: `Your ${noun} is kept. Try again.` };
    } finally {
      posting = false;
    }
  }
</script>

<section class="confirm" aria-label={tip ? "Record a tip" : "Post to board"}>
  <div class="top">
    <button type="button" class="back" onclick={onCancel}>‹ Cancel</button>
    <span class="st-status is-board">Simulated roles</span>
  </div>
  <h2>{tip ? "Record a tip" : "Post to board"}</h2>
  {#if tip}
    <p class="helper">Say what you'd tell a new hire. A lead checks it before it goes in the docs.</p>
  {/if}

  <div class="st-field">
    <label for="post-question">{tip ? "Tip" : "Your question"}</label>
    <div class="q-row">
      <textarea id="post-question" class="st-input q" rows={tip ? 4 : 3} bind:value={text} oninput={() => (offScript = false)}></textarea>
      <MicButton
        phase={o.phase}
        latched={o.latched}
        label={tip ? "Hold to say your tip" : "Hold to re-say"}
        word={tip ? "Say" : "Re-say"}
        disabled={posting}
        onPress={() => op.press()}
        onRelease={() => op.release()}
        onCancel={() => op.pointerCancel()}
        onLost={() => op.captureLost()}
      />
    </div>
    <small class="hint">{tip ? "Type it, or hold Say to say it." : "Tap to edit, or hold Re-say to say it again."}</small>
  </div>
  {#if notice}
    <TooLoud tone={notice.tone} title={notice.title} body={notice.body} onRetry={() => op.dismiss()} />
  {/if}

  {#if vehicle || job}
    <div class="st-field">
      <span class="lbl">Tagged so people can find it</span>
      <div class="tags">
        {#if vehicle}
          <button type="button" class="st-chip" aria-label="Remove {vehicle}" onclick={() => (vehicle = null)}>{vehicle} <span aria-hidden="true">×</span></button>
        {/if}
        {#if job}
          {@const title = docTitle(docs, job)}
          <button type="button" class="st-chip" aria-label="Remove {title}" onclick={() => (job = null)}>{title} <span aria-hidden="true">×</span></button>
        {/if}
      </div>
    </div>
  {/if}

  <div class="st-field">
    <span class="lbl">Posting as</span>
    <div class="me">{employee.name}<small>{roleName(employee.role)} · ID {employee.id}</small></div>
  </div>

  {#if offScript || (o.outcome?.kind === "not_in_script")}
    <div class="off" role="status">
      <p>{OFF_SCRIPT}</p>
      <div class="lines" role="group" aria-label="Scripted lines">
        {#each lines as line (line.id)}
          <button type="button" class="st-chip" class:is-on={text === line.text} onclick={() => ((text = line.text), (offScript = false), op.dismiss())}>{line.text}</button>
        {/each}
      </div>
    </div>
  {/if}
  {#if problem}
    <TooLoud tone={problem.tone} title={problem.title} body={problem.body} />
  {/if}

  <div class="st-actions">
    <button type="button" class="st-btn" onclick={onCancel}>Cancel</button>
    <button type="button" class="st-btn is-primary" disabled={posting || pilot === null || o.phase !== "idle" || !text.trim()} onclick={post}>{tip ? "Save tip" : "Post"}</button>
  </div>
</section>

<style>
  .confirm { display: flex; flex-direction: column; gap: var(--space-3); }
  .top { display: flex; justify-content: space-between; align-items: center; }
  .back { background: none; border: 0; padding: 0; min-height: var(--size-touch); font: 600 12px/1.2 var(--font-sans); color: var(--ink-muted); cursor: pointer; }
  h2 { margin: 0; font: 700 16px/1.3 var(--font-sans); color: var(--ink); }
  .helper { margin: 0; font: 400 12px/1.4 var(--font-sans); color: var(--ink-muted); }
  .q-row { display: flex; gap: var(--space-2); align-items: flex-start; }
  .q { flex: 1; min-width: 0; resize: vertical; font-family: var(--font-sans); }
  .hint { font: 400 10px/1.3 var(--font-sans); color: var(--ink-faint); }
  .lbl { font: 800 10px/1.2 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; color: var(--ink-faint); }
  .tags { display: flex; flex-wrap: wrap; gap: 6px; }
  .tags .st-chip { cursor: pointer; min-height: 30px; }
  .me { padding: 9px 11px; border-radius: var(--radius-sm); background: var(--surface); border: 1px solid var(--line); font: 400 12px/1.3 var(--font-sans); color: var(--ink); }
  .me small { display: block; font-size: 10px; color: var(--ink-faint); }
  .off { display: flex; flex-direction: column; gap: var(--space-2); }
  .off p { margin: 0; font: 600 12px/1.4 var(--font-sans); color: var(--ink); }
  .lines { display: flex; flex-direction: column; gap: 6px; }
  .lines .st-chip { white-space: normal; text-align: left; border-radius: var(--radius-md); min-height: var(--size-touch); cursor: pointer; }
</style>
