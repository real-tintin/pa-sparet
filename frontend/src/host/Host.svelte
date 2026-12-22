<script lang="ts">
  import { onMount } from 'svelte';
  import { api, ApiError, message } from '../lib/api';
  import { LiveConnection } from '../lib/live.svelte';
  import type { HostView } from '../lib/types';
  import Control from './Control.svelte';
  import Editor from './Editor.svelte';
  import Games from './Games.svelte';

  let loggedIn = $state<boolean | null>(null);
  let pin = $state('');
  let error = $state('');
  let busy = $state(false);
  let live = $state.raw<LiveConnection<HostView> | null>(null);
  let page = $state(location.hash);
  let unsaved = $state(false);

  const editing = $derived(page.match(/^#redigera\/([\w-]+)$/)?.[1]);
  const controlling = $derived(page === '#spela');

  function enter() {
    loggedIn = true;
    live?.close();
    live = new LiveConnection<HostView>('host');
  }

  onMount(() => {
    api('GET', '/host/me').then(enter, (e) => {
      loggedIn = false;
      if (!(e instanceof ApiError && e.status === 401)) error = message(e);
    });
    return () => live?.close();
  });

  $effect(() => {
    if (live?.status === 'denied') loggedIn = false;
  });

  async function login(event: SubmitEvent) {
    event.preventDefault();
    busy = true;
    error = '';
    try {
      await api('POST', '/host/login', { pin });
      pin = '';
      enter();
    } catch (e) {
      error = message(e);
    } finally {
      busy = false;
    }
  }

  async function logout() {
    await api('POST', '/host/logout').catch(() => {});
    live?.close();
    live = null;
    loggedIn = false;
  }

  function navigate() {
    const leavingEditor = editing && location.hash !== page;
    if (leavingEditor && unsaved && !confirm('Lämna utan att spara ändringarna?')) {
      history.replaceState(null, '', page);
      return;
    }
    unsaved = false;
    page = location.hash;
  }
</script>

<svelte:head><title>Spelledare – På spåret hemma</title></svelte:head>
<svelte:window
  onhashchange={navigate}
  onbeforeunload={(event) => unsaved && event.preventDefault()}
/>

{#if loggedIn === false}
  <main class="login">
    <form class="paper" onsubmit={login}>
      <h1>Spelledare</h1>
      <label class="field">
        Värdkod
        <input
          type="password"
          inputmode="numeric"
          autocomplete="current-password"
          bind:value={pin}
          required
        />
        <small>Står i terminalen där spelet startades.</small>
      </label>
      {#if error}<p class="error" role="alert">{error}</p>{/if}
      <button class="btn primary" disabled={busy}>Logga in</button>
    </form>
  </main>
{:else if loggedIn && live}
  <nav>
    <a href="#spel" aria-current={!controlling && !editing ? 'page' : undefined}>Mina spel</a>
    {#if live.view}
      <a href="#spela" aria-current={controlling ? 'page' : undefined}>Spelet pågår</a>
    {/if}
    <a href="/tv" target="_blank" rel="noopener">Öppna tv-vyn</a>
    <button onclick={logout}>Logga ut</button>
  </nav>
  <main>
    {#if live.status === 'lost'}
      <p class="error" role="status">Ingen kontakt med spelservern. Återansluter …</p>
    {/if}
    {#if editing}
      {#key editing}<Editor id={editing} bind:unsaved />{/key}
    {:else if controlling && live.view}
      <Control {live} view={live.view} />
    {:else if controlling && live.view === undefined}
      <p class="light">Ansluter …</p>
    {:else}
      <Games running={live.view ?? null} />
    {/if}
  </main>
{:else}
  <p class="light">Ansluter …</p>
{/if}

<style>
  main {
    max-width: 78rem;
    margin: auto;
    padding: 1rem;
  }

  .login {
    display: grid;
    place-items: center;
    min-height: 100dvh;
  }

  .login form {
    display: grid;
    gap: 1rem;
    width: min(22rem, 100%);
    padding: 1.6rem;
  }

  nav {
    display: flex;
    flex-wrap: wrap;
    gap: 0 0.4rem;
    padding: 0 0.6rem;
    border-bottom: 3px solid var(--brass);
    background: var(--green-dark);
  }

  nav > * {
    display: inline-flex;
    align-items: center;
    min-height: 46px;
    padding: 0 0.7rem;
    border: 0;
    background: none;
    color: var(--paper);
    text-decoration: none;
  }

  nav > *:hover {
    text-decoration: underline;
  }

  nav [aria-current] {
    background: var(--brass);
    color: var(--ink);
    font-weight: 700;
  }

  nav button {
    margin-left: auto;
  }

  .light {
    padding: 1rem;
    color: var(--paper);
  }
</style>
