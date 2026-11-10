<script lang="ts">
  let {
    vehicle,
    vehicles,
    onChange,
  }: { vehicle: string | null; vehicles: string[]; onChange: (v: string | null) => void } = $props();

  let open = $state(false);
  const label = $derived(vehicle ?? "Any vehicle");
  const choices = $derived<[string | null, string][]>([...vehicles.map((v): [string, string] => [v, v]), [null, "Any vehicle"]]);

  function pick(v: string | null) {
    open = false;
    if (v !== vehicle) onChange(v);
  }
</script>

<div class="wrap">
  <button
    type="button"
    class="st-vehicle"
    class:is-unset={vehicle === null}
    aria-label="Vehicle: {label}"
    aria-haspopup="listbox"
    aria-expanded={open}
    onclick={() => (open = !open)}
  >
    {label} <span aria-hidden="true">▾</span>
  </button>
  {#if open}
    <div
      class="menu"
      role="listbox"
      aria-label="Vehicle"
      tabindex="-1"
      onkeydown={(e) => {
        if (e.key === "Escape") open = false;
      }}
    >
      {#each choices as [v, name] (name)}
        <button type="button" role="option" aria-selected={v === vehicle} class="st-chip" class:is-on={v === vehicle} onclick={() => pick(v)}>
          {name}
        </button>
      {/each}
    </div>
  {/if}
</div>

<style>
  .wrap { position: relative; }
  .st-vehicle { border: 0; cursor: pointer; }
  .menu { position: absolute; right: 0; top: calc(100% + var(--space-1)); z-index: 2; display: flex; flex-direction: column; gap: var(--space-1); padding: var(--space-2); min-width: 150px; background: var(--surface); border: 1px solid var(--line-strong); border-radius: var(--radius-md); }
  .menu .st-chip { text-align: left; cursor: pointer; min-height: var(--size-touch); }
</style>
