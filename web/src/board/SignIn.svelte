<script lang="ts">
  // Role-play sign-in: an employee ID looked up on the shop's fictional roster. The lookup only shows
  // who that is; Continue sets the API's employee header and this device's person together. Every
  // lookup belongs to one attempt; editing or picking an ID, Not you? and leaving this screen end it,
  // so a lookup that resolves late is dropped. The fictional roster is listed; picking fills the ID.
  import { onDestroy, onMount } from "svelte";
  import { ApiError, type Api } from "../lib/api";
  import type { Employee } from "../lib/types";
  import { roleName } from "./board";

  let {
    api,
    onSignedIn,
    title = "Who are you?",
  }: { api: Pick<Api, "roster" | "signin" | "setEmployee" | "signout">; onSignedIn: (e: Employee) => void; title?: string } = $props();

  let id = $state("");
  let found = $state<Employee | null>(null);
  let problem = $state<string | null>(null);
  let looking = $state(false);
  let attempt = 0;
  /** Ends the current attempt: a lookup still in flight is dropped when it resolves. */
  function invalidate() {
    attempt++;
    looking = false;
    found = null;
    problem = null;
  }
  let roster = $state<Employee[]>([]);
  onMount(() => {
    api.roster().then((r) => (roster = r.roster), () => {});
  });

  // Tapping a name on the roster signs that person in straight away; typing an ID still looks it up
  // first and asks "That's ...?" before going on.
  async function choose(e: Employee) {
    id = e.id;
    invalidate();
    await lookUp();
    if (found && found.id === e.id) proceed();
  }

  async function lookUp() {
    const who = id.trim();
    if (!who || looking) return;
    const mine = ++attempt;
    looking = true;
    problem = null;
    found = null;
    try {
      const emp = await api.signin(who);
      if (mine === attempt) found = emp;
    } catch (e) {
      if (mine === attempt) {
        problem = e instanceof ApiError && e.status === 401 ? "That ID isn't on the roster." : "Couldn't reach ShopTalk on this computer.";
      }
    } finally {
      if (mine === attempt) looking = false;
    }
  }

  function notMe() {
    invalidate();
    api.signout();
  }

  // The header and the visible person are committed together, for this attempt only.
  function proceed() {
    if (!found) return;
    const emp = found;
    attempt++;
    api.setEmployee(emp.id);
    onSignedIn(emp);
  }

  onDestroy(() => {
    attempt++;
  });
</script>

<section class="signin" aria-label="Sign in">
  <h2>{title}</h2>
  <p class="sub">Tap your name. <span class="sim-note">Roles are simulated for this pilot.</span> Your name goes on every post and answer.</p>
  {#if roster.length}
    <div class="people" role="group" aria-label="People on the roster">
      {#each roster as e (e.id)}
        <button type="button" class="person" class:is-on={id === e.id} disabled={looking} onclick={() => choose(e)}>
          <b>{e.name}</b> <small>{roleName(e.role)}, {e.bay}, ID {e.id}</small>
        </button>
      {/each}
    </div>
    <p class="or">Or enter your employee ID</p>
  {/if}
  <form
    class="st-field"
    onsubmit={(e) => {
      e.preventDefault();
      void lookUp();
    }}
  >
    <label for="employee-id" class:visually-hidden={roster.length > 0}>Employee ID</label>
    <input id="employee-id" class="st-input id" type="text" inputmode="numeric" autocomplete="off" bind:value={id} oninput={invalidate} />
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
        <div>{found.name}<small>{roleName(found.role)}, {found.bay}</small></div>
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
  h2 { margin: var(--space-2) 0 0; font: 700 16px/1.3 var(--font-sans); color: var(--ink); }
  p { margin: 0; }
  .sub { font: 400 13px/1.4 var(--font-sans); color: var(--ink-muted); }
  .sim-note { color: var(--ink); font-weight: 600; }
  .or { margin-top: var(--space-2); font: 800 10px/1.2 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; color: var(--ink-faint); }
  .id { font: 800 26px/1.2 var(--font-sans); letter-spacing: .12em; text-align: center; }
  .lbl { font: 800 10px/1.2 var(--font-sans); letter-spacing: .08em; text-transform: uppercase; color: var(--ink-faint); }
  .me { display: flex; justify-content: space-between; align-items: center; padding: 9px 11px; border-radius: var(--radius-sm); background: var(--surface); border: 1px solid var(--line); font: 400 12px/1.3 var(--font-sans); color: var(--ink); }
  .me small { display: block; font-size: 10px; color: var(--ink-faint); }
  .link { background: none; border: 0; padding: 0; min-height: var(--size-touch); font: 400 11px/1.2 var(--font-sans); color: var(--link); cursor: pointer; }
  .people { display: flex; flex-direction: column; gap: 6px; }
  .person { display: flex; justify-content: space-between; align-items: center; gap: var(--space-2); min-height: 56px; padding: 0 var(--space-4); border-radius: var(--radius-lg); background: var(--surface); border: 1px solid var(--line-strong); color: var(--ink); font: 400 14px/1.3 var(--font-sans); text-align: left; cursor: pointer; }
  .person b { font-weight: 700; }
  .person small { font-size: 10px; color: var(--ink-faint); }
  .person.is-on { border-color: var(--signal-edge); }
  .visually-hidden { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
  .problem { font: 400 12px/1.4 var(--font-sans); color: var(--ink); }
</style>
