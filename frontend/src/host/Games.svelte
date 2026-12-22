<script lang="ts">
  import { onMount } from 'svelte';
  import { api, message, upload } from '../lib/api';
  import { KIND } from '../lib/labels';
  import type { GameSummary, HostView } from '../lib/types';

  let { running }: { running: HostView | null } = $props();

  let games = $state<GameSummary[] | null>(null);
  let error = $state('');
  let busy = $state(false);

  async function run(action: () => Promise<unknown>) {
    if (busy) return;
    busy = true;
    error = '';
    try {
      await action();
    } catch (e) {
      error = message(e);
    } finally {
      busy = false;
    }
  }

  const load = async () => (games = await api<GameSummary[]>('GET', '/games'));
  onMount(() => void run(load));

  const create = () =>
    run(async () => {
      const game = await api<GameSummary>('POST', '/games');
      location.hash = `#redigera/${game.id}`;
    });

  const start = (game: GameSummary) =>
    run(async () => {
      const unfinished = running && running.phase !== 'finished';
      if (unfinished && !confirm('Ett spel pågår redan. Avsluta det och starta ett nytt?')) return;
      await api('POST', '/live', { game_id: game.id });
      location.hash = '#spela';
    });

  const remove = (game: GameSummary) =>
    run(async () => {
      if (!confirm(`Ta bort ”${game.title}”? Det går inte att ångra.`)) return;
      await api('DELETE', `/games/${game.id}`);
      await load();
    });

  const importGame = (input: HTMLInputElement) =>
    run(async () => {
      const file = input.files?.[0];
      input.value = '';
      if (!file) return;
      await upload('/import', file);
      await load();
    });
</script>

<div class="top">
  <h1>Mina spel</h1>
  <button class="btn primary" onclick={create} disabled={busy}>Nytt spel</button>
  <label class="btn">
    Importera
    <input
      class="visually-hidden"
      type="file"
      accept=".zip"
      onchange={(event) => importGame(event.currentTarget)}
    />
  </label>
</div>
{#if error}<p class="error" role="alert">{error}</p>{/if}
{#if games?.length === 0}
  <p class="empty">Här är det tomt. Skapa ett nytt spel eller importera ett.</p>
{/if}
<ul>
  {#each games ?? [] as game (game.id)}
    <li class="paper">
      <h2>{game.title || 'Namnlöst spel'}</h2>
      <p>{game.rounds.map((kind) => KIND[kind].name).join(' · ') || 'Inga omgångar ännu'}</p>
      {#if game.problems.length}
        <p class="todo">
          {game.problems.length === 1 ? '1 sak kvar' : `${game.problems.length} saker kvar`} att fixa
          innan spelet kan startas.
        </p>
      {/if}
      <div>
        <button
          class="btn primary"
          onclick={() => start(game)}
          disabled={busy || game.problems.length > 0}
        >
          Starta
        </button>
        <a class="btn" href="#redigera/{game.id}">Redigera</a>
        <a class="btn" href="/api/games/{game.id}/export" download>Exportera</a>
        <button class="btn danger" onclick={() => remove(game)} disabled={busy}>Ta bort</button>
      </div>
    </li>
  {/each}
</ul>

<style>
  .top {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.6rem;
    margin: 0.5rem 0 1rem;
    color: var(--paper);
  }

  h1 {
    flex: 1;
  }

  .top label:focus-within {
    outline: 3px solid var(--brass);
    outline-offset: 2px;
  }

  .empty {
    color: var(--paper);
  }

  ul {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(26rem, 100%), 1fr));
    gap: 1rem;
    margin: 1rem 0;
    padding: 0;
    list-style: none;
  }

  li {
    display: flex;
    flex-direction: column;
    gap: 0.4rem;
    padding: 1.2rem;
  }

  li div {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-top: auto;
    padding-top: 0.5rem;
  }

  .todo {
    color: var(--red-dark);
    font-weight: 600;
  }
</style>
