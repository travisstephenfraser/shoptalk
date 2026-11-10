<script lang="ts">
  // Role-play sign-in: an employee ID looked up on the shop's fictional roster. The lookup sets the
  // API's employee header; Continue makes it this device's person, Not you? clears it. The fictional
  // roster is listed; picking a person fills the ID.
  import { onDestroy, onMount } from "svelte";
  import { ApiError, type Api } from "../lib/api";
  import type { Employee } from "../lib/types";
  import { roleName } from "./board";

  let { api, onSignedIn }: { api: Pick<Api, "roster" | "signin" | "signout">; onSignedIn: (e: Employee) => void } = $props();

  let id = $state("");
  let found = $state<Employee | null>(null);
  let problem = $state<string | null>(null);
  let looking = $state(false);
  let done = false;
  let roster = $state<Employee[]>([]);
  onMount(() => {
    api.roster().then((r) => (roster = r.roster), () => {});
  });

  function choose(e: Employee) {
    id = e.id;
    found = null;
    problem = null;
  }

  async function lookUp() {
    const who = id.trim();
    if (!who || looking) return;
    looking = true;
    problem = null;
    found = null;
    try {
      found = await api.signin(who);
    } catch (e) {
      api.signout();
      problem = e instanceof ApiError && e.status === 401 ? "That ID isn't on the roster." : "Couldn't reach ShopTalk on this computer.";
    } finally {
      looking = false;
    }
  }

  function notMe() {
    api.signout();
    found = null;
    problem = null;
  }

  function proceed() {
    if (!found) return;
    done = true;
    onSignedIn(found);
  }

  // Leaving after a lookup without Continue must not leave someone signed in to the API.
  onDestroy(() => {
    if (found && !done) api.signout();
  });
</script>

<section class="signin" aria-label="Sign in">
  <span class="st-status is-board sim">Simulated roles</span>
  <h2>Enter your employee ID</h2>
  <p class="note">Pilot roles are simulated: sign in as any person on the list</p>
  <p class="sub">Once per device. Your name goes on every post and answer.</p>
  {#if roster.length}
    <div class="people" role="group" aria-label="People on the roster">
      {#each roster as e (e.id)}
        <button type="button" class="person" class:is-on={id === e.id} onclick={() => choose(e)}>
          <b>{e.name}</b> <small>{roleName(e.role)} · {e.bay} · ID {e.id}</small>
        </button>
      {/each}
    </div>
  {/if}
  <form
    class="st-field"
    onsubmit={(e) => {
      e.preventDefault();
      void lookUp();
    }}
  >
    <label for="employee-id">Employee ID</label>
    <input id="employee-id" class="st-input id" type="text" inputmode="numeric" autocomplete="off" bind:value={id} oninput={() => (found = null)} />
    {#if !found}
      <div class="st-actions is-single">
        <button type="submit" class="st-btn is-primary" disabled={looking || !id.trim()}>Look up</button>
      </div>
    {/if}
  </form>
  {#if problem}
    <p class="problem" role="status">{problem}</p>
  {/if}
  {#if found}
    <div class="st-field">
      <span class="lbl">That's</span>
      <div class="me">
        <div>{found.name}<small>{roleName(found.role)} · {found.bay}</small></div>
        <button type="button" class="link" onclick={notMe}>Not you?</button>
      </div>
    </div>
    <div class="st-actions is-single">
      <button type="button" class="st-btn is-primary" onclick={proceed}>Continue</button>
    </div>
  {/if}
</section>

<style>
  .signin { display: flex; flex-direction: column; gap: var(--space-3); }
  .sim { align-self: flex-start; }
  h2 { margin: var(--space-2) 0 0; font: 700 16px/1.3 var(--font-sans); color: var(--ink); }
  p { margin: 0; }
  .note { font: 600 12px/1.4 var(--font-sans); color: var(--ink); }
  .sub { font: 400 11px/1.4 var(--font-sans); color: var(--ink-muted); }
  .id { font: 800 26px/1.2 var(--font-sans); letter-spacing: .12em; text-align: center; }
  .lbl { font: 800 10px/1.2 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; color: var(--ink-faint); }
  .me { display: flex; justify-content: space-between; align-items: center; padding: 9px 11px; border-radius: var(--radius-sm); background: var(--surface); border: 1px solid var(--line); font: 400 12px/1.3 var(--font-sans); color: var(--ink); }
  .me small { display: block; font-size: 10px; color: var(--ink-faint); }
  .link { background: none; border: 0; padding: 0; min-height: var(--size-touch); font: 400 11px/1.2 var(--font-sans); color: var(--link); cursor: pointer; }
  .people { display: flex; flex-direction: column; gap: 6px; }
  .person { display: flex; justify-content: space-between; align-items: center; gap: var(--space-2); min-height: var(--size-touch); padding: 0 11px; border-radius: var(--radius-md); background: var(--surface); border: 1px solid var(--line); color: var(--ink); font: 400 12px/1.3 var(--font-sans); text-align: left; cursor: pointer; }
  .person b { font-weight: 700; }
  .person small { font-size: 10px; color: var(--ink-faint); }
  .person.is-on { border-color: var(--signal-edge); }
  .problem { font: 400 12px/1.4 var(--font-sans); color: var(--ink); }
</style>
