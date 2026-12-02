<script lang="ts">
  import type { Phase } from "../lib/operation";
  import { ICON } from "../app/icons";

  let {
    phase,
    latched = false,
    level = 0,
    disabled = false,
    onPress,
    onRelease,
    onCancel,
    onLost,
  }: {
    phase: Phase;
    latched?: boolean;
    level?: number;
    disabled?: boolean;
    onPress: () => void;
    onRelease: () => void;
    onCancel: () => void;
    onLost: () => void;
  } = $props();

  const live = $derived(phase === "recording");
  const working = $derived(phase === "stopping" || phase === "transcribing" || phase === "asking");
  const SHAPE = [0.3, 0.7, 1, 0.55, 0.8, 0.4, 0.65, 0.25];
  const bars = $derived(SHAPE.map((k) => Math.round(15 + 85 * k * Math.min(1, level * 6))));
  const isKey = (e: KeyboardEvent) => e.key === " " || e.key === "Enter";
  // A keyboard hold in progress. If focus leaves mid-hold, the key-up lands elsewhere, so the hold is
  // cancelled on blur; a tap-latched recording (key already up) is deliberate and keeps going.
  let keyHeld = false;
</script>

<button
  type="button"
  class="st-ptt"
  class:is-live={live}
  disabled={disabled || working}
  onpointerdown={(e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    try {
      e.currentTarget.setPointerCapture?.(e.pointerId);
    } catch {
      /* no capture for this pointer */
    }
    onPress();
  }}
  onpointerup={() => onRelease()}
  onpointercancel={() => onCancel()}
  onlostpointercapture={() => onLost()}
  onkeydown={(e) => {
    if (!isKey(e)) return;
    e.preventDefault();
    if (e.repeat) return;
    keyHeld = true;
    onPress();
  }}
  onkeyup={(e) => {
    if (!isKey(e)) return;
    e.preventDefault();
    keyHeld = false;
    onRelease();
  }}
  onblur={() => {
    if (!keyHeld) return;
    keyHeld = false;
    onCancel();
  }}
  oncontextmenu={(e) => e.preventDefault()}
>
  {#if live && latched}
    Tap to send
    <small>Recording. Tap again when you're done</small>
  {:else if live}
    Release to ask
  {:else}
    <span class="row">{@html ICON.mic}Hold to ask</span>
    {#if phase === "requesting"}
      <small>Opening the microphone</small>
    {:else if working}
      <small>Working on it</small>
    {:else}
      <small>or tap to start, tap to stop</small>
    {/if}
  {/if}
  {#if live}
    <span class="st-meter" aria-hidden="true">
      {#each bars as h, i (i)}<i style="height: {h}%"></i>{/each}
    </span>
  {/if}
</button>

<style>
  .st-ptt { cursor: pointer; touch-action: none; user-select: none; -webkit-user-select: none; -webkit-touch-callout: none; }
  .st-ptt:disabled { cursor: default; opacity: .6; }
  .row { display: inline-flex; align-items: center; gap: 10px; }
</style>
