<script lang="ts">
  // Role-play sign-in: an employee ID looked up on the shop's fictional roster. The lookup sets the
  // API's employee header; Continue makes it this device's person, Not you? clears it.
  import { onDestroy } from "svelte";
  import { ApiError, type Api } from "../lib/api";
  import type { Employee } from "../lib/types";
  import { roleName } from "./board";

  let { api, onSignedIn }: { api: Pick<Api, "signin" | "signout">; onSignedIn: (e: Employee) => void } = $props();

  let id = $state("");
  let found = $state<Employee | null>(null);
  let problem = $state<string | null>(null);
  let looking = $state(false);
  let done = false;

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
  .problem { font: 400 12px/1.4 var(--font-sans); color: var(--ink); }
</style>
