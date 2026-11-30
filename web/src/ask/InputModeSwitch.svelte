<script lang="ts">
  // One quiet toggle under the main input: the other way to ask.
  import type { InputMode } from "../lib/operation";

  let { mode, onChange }: { mode: InputMode; onChange: (m: InputMode) => void } = $props();
  const other = $derived<InputMode>(mode === "voice" ? "type" : "voice");
</script>

<div class="toggle" role="group" aria-label="Input">
  <button type="button" onclick={() => onChange(other)}>
    {other === "type" ? "Type instead" : "Talk instead"}
  </button>
</div>

<style>
  .toggle { display: flex; justify-content: center; }
  button { min-height: var(--size-touch); padding: 0 var(--space-3); background: none; border: 0; font: 600 12px/1.2 var(--font-sans); color: var(--link); cursor: pointer; }
</style>
