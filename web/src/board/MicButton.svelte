<script lang="ts">
  // The board's small mic: the same hold-or-tap gesture as Ask's hold-to-ask button, sized to sit
  // beside a text field. Its accessible name stays fixed; the visible word follows the phase.
  import type { Phase } from "../lib/operation";

  let {
    phase,
    latched = false,
    label,
    word = "Mic",
    disabled = false,
    onPress,
    onRelease,
    onCancel,
    onLost,
  }: {
    phase: Phase;
    latched?: boolean;
    label: string;
    word?: string;
    disabled?: boolean;
    onPress: () => void;
    onRelease: () => void;
    onCancel: () => void;
    onLost: () => void;
  } = $props();

  const live = $derived(phase === "recording");
  const working = $derived(phase === "stopping" || phase === "transcribing" || phase === "asking");
  const shown = $derived(live ? (latched ? "Stop" : "Release") : phase === "requesting" ? "…" : working ? "…" : word);
  const isKey = (e: KeyboardEvent) => e.key === " " || e.key === "Enter";
  // A keyboard hold in progress. If focus leaves mid-hold, the key-up lands elsewhere, so the hold is
  // cancelled on blur; a tap-latched recording (key already up) is deliberate and keeps going.
  let keyHeld = false;
</script>

<button
  type="button"
  class="mic"
  class:is-live={live}
  aria-label={label}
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
  {shown}
</button>

<style>
  .mic { flex: none; min-width: var(--size-touch); height: var(--size-touch); padding: 0 10px; border-radius: var(--radius-md); border: 0; background: var(--signal); color: var(--on-signal); font: 800 11px/1 var(--font-sans); text-transform: uppercase; cursor: pointer; touch-action: none; user-select: none; -webkit-user-select: none; -webkit-touch-callout: none; }
  .mic.is-live { background: var(--caution-fill); color: var(--on-caution-fill); }
  .mic:disabled { cursor: default; opacity: .6; }
</style>
