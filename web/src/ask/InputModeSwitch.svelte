<script lang="ts">
  import type { InputMode } from "../lib/operation";

  let { mode, onChange }: { mode: InputMode; onChange: (m: InputMode) => void } = $props();
  const MODES: [InputMode, string][] = [["voice", "Voice"], ["type", "Type"]];
</script>

<div class="st-switch" role="group" aria-label="Input">
  {#each MODES as [m, label] (m)}
    <button type="button" aria-pressed={mode === m} onclick={() => mode !== m && onChange(m)}>
      <span class:is-on={mode === m}>{label}</span>
    </button>
  {/each}
</div>

<style>
  button { background: none; border: 0; padding: 0; margin: 0; font: inherit; cursor: pointer; display: inline-flex; }
  button span { display: inline-block; }
</style>
