<script lang="ts">
  import { api, message } from '../lib/api';
  import Countdown from '../lib/Countdown.svelte';
  import { KIND, roundTitle } from '../lib/labels';
  import type { LiveConnection } from '../lib/live.svelte';
  import TeamTag from '../lib/TeamTag.svelte';
  import type { HostView, SecretPart } from '../lib/types';

  let { live, view }: { live: LiveConnection<HostView>; view: HostView } = $props();

  let error = $state('');
  let busy = $state(false);
  let address = $state('');
  let editAddress = $state(false);

  const braker = $derived(view.teams.find((team) => team.id === view.braked));
  const secret = $derived(view.secret);
  const team = (id: string) => view.teams.find((t) => t.id === id);
  const lastItem = $derived(!view.question || view.question.number === view.question.total);

  const nextLabel = $derived.by(() => {
    const next = view.clue && secret?.clues?.[view.clue.number];
    switch (view.phase) {
      case 'lobby':
        return 'Starta spelet';
      case 'intro':
        return secret?.clues
          ? `Avgång! Första ledtråden (${secret.clues[0].points} p)`
          : 'Visa frågan';
      case 'clue':
        return next ? `Nästa ledtråd (${next.points} p)` : 'Avsluta resan';
      case 'braked':
        return `${braker?.name} svarar …`;
      case 'ready':
        return 'Öppna för svar';
      case 'question':
        return 'Stäng frågan';
      case 'judging':
        return 'Visa rätt svar';
      case 'reveal':
        return lastItem ? 'Visa ställningen' : 'Nästa fråga';
      case 'scores':
        return view.round && view.round.number < view.round.total
          ? 'Nästa omgång'
          : 'Till slutstationen';
      default:
        return '';
    }
  });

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

  const act = (action: string, fields = {}) => run(() => live.send(action, fields));
  const step = (action: string) => act(action, { step: view.step });

  const adjust = (team_id: string, points: number) => act('adjust', { team_id, points });

  function skip() {
    if (confirm('Hoppa över resten av omgången?')) void step('skip_round');
  }

  function removeTeam(id: string) {
    if (confirm(`Ta bort ${team(id)?.name} och lagets poäng?`))
      void act('remove_team', { team_id: id });
  }

  function releasePhone(id: string) {
    const text = `Låt ${team(id)?.name} byta telefon? Den nya telefonen går med med samma lagnamn.`;
    if (confirm(text)) void act('release_phone', { team_id: id });
  }

  function stop() {
    if (view.phase !== 'finished' && !confirm('Avsluta spelet för alla?')) return;
    void run(async () => {
      await api('DELETE', '/live');
      location.hash = '#spel';
    });
  }

  function saveAddress(event: SubmitEvent) {
    event.preventDefault();
    void run(async () => {
      await live.send('set_base_url', { url: address });
      editAddress = false;
    });
  }
</script>

{#snippet answerTo(part: SecretPart)}
  <p class="answer">
    Rätt svar: <strong data-testid="host-answer">{part.answer}</strong>
    {#if part.accepted.length}<small>Godkänns också: {part.accepted.join(', ')}</small>{/if}
  </p>
{/snippet}

{#snippet attemptsAt(part: SecretPart, index: number)}
  {#if part.attempts.length}
    <h2>Lagens svar</h2>
    <ul class="attempts" data-testid="attempts">
      {#each part.attempts as attempt (attempt.team_id)}
        {@const by = team(attempt.team_id)}
        {#if by}
          <li>
            <TeamTag team={by} />
            <span class="text">{attempt.text}</span>
            <b>{attempt.points} p</b>
            {#if view.phase === 'judging' || view.phase === 'reveal'}
              <div
                class="verdict"
                role="group"
                aria-label="Bedöm svaret från {by.name}{secret && secret.parts.length > 1
                  ? ` på delfråga ${index + 1}`
                  : ''}"
              >
                <button
                  class:on={attempt.correct}
                  aria-pressed={attempt.correct}
                  onclick={() => act('judge', { team_id: by.id, correct: true, part: index })}
                >
                  Rätt
                </button>
                <button
                  class="no"
                  class:on={!attempt.correct}
                  aria-pressed={!attempt.correct}
                  onclick={() => act('judge', { team_id: by.id, correct: false, part: index })}
                >
                  Fel
                </button>
              </div>
            {:else}
              <small>{attempt.suggestion ? 'Verkar rätt' : 'Verkar fel'}</small>
            {/if}
          </li>
        {/if}
      {/each}
    </ul>
  {:else if view.phase === 'judging'}
    <p>Inget lag svarade.</p>
  {/if}
{/snippet}

<div class="layout">
  <section class="paper now" data-phase={view.phase}>
    {#if view.round}
      <p class="where">
        Omgång {view.round.number} av {view.round.total} · {KIND[view.round.kind].name}
        {#if view.question}· Fråga {view.question.number} av {view.question.total}{/if}
      </p>
      <h1>{roundTitle(view.round)}</h1>
    {:else}
      <h1>{view.phase === 'finished' ? 'Spelet är slut' : view.game_title}</h1>
    {/if}

    {#if view.phase === 'lobby'}
      <p>Lagen går med på sina telefoner. Starta när alla är med.</p>
      <p class="pin">PIN-kod <strong>{view.pin}</strong></p>
    {/if}

    {#if secret && view.phase !== 'scores'}
      {#if secret.clues}
        {@render answerTo(secret.parts[0])}
        <ol class="clues">
          {#each secret.clues as clue, i (i)}
            <li
              class:current={view.clue?.number === i + 1}
              class:past={view.phase === 'reveal' || (view.clue && view.clue.number > i + 1)}
            >
              <b>{clue.points}</b>
              {#if clue.image}<img src={clue.image} alt="" />{/if}
              <span>{clue.text || 'Bara bild'}</span>
            </li>
          {/each}
        </ol>
      {:else if view.phase === 'question' && view.deadline}
        {#key view.deadline}<Countdown deadline={view.deadline} now={live.now} />{/key}
      {/if}

      {#if secret.spotify || secret.audio || secret.cue}
        <div class="music">
          {#if secret.spotify}
            <a class="btn primary" href="spotify:track:{secret.spotify}">Öppna i Spotify</a>
            <a
              href="https://open.spotify.com/track/{secret.spotify}"
              target="_blank"
              rel="noopener noreferrer"
            >
              Öppna i webbläsaren
            </a>
          {/if}
          {#if secret.audio && view.phase !== 'intro'}
            <button class="btn" onclick={() => act('play_audio')} disabled={busy}>
              {view.audio_playing ? 'Spela från början' : 'Spela klippet på tv:n'}
            </button>
            {#if view.audio_playing}
              <button class="btn" onclick={() => act('stop_audio')} disabled={busy}>Stoppa</button>
            {/if}
          {/if}
          {#if secret.cue}<p>{secret.cue}</p>{/if}
        </div>
      {/if}

      {#each secret.parts as part, i (i)}
        {#if !secret.clues}
          <p class="question">{secret.parts.length > 1 ? `${i + 1}. ` : ''}{part.text}</p>
          {@render answerTo(part)}
        {/if}
        {@render attemptsAt(part, i)}
        {#if part.fact}<p class="fact"><b>Fakta:</b> {part.fact}</p>{/if}
      {/each}
    {/if}

    {#if error}<p class="error" role="alert">{error}</p>{/if}

    <div class="actions">
      {#if view.phase !== 'finished'}
        <button
          class="btn primary next"
          data-testid="next"
          onclick={() => step('next')}
          disabled={busy || view.phase === 'braked' || !view.teams.length}
        >
          {nextLabel}
        </button>
      {/if}
      {#if view.phase === 'braked'}
        <button class="btn" onclick={() => act('release_brake')} disabled={busy}>
          Släpp bromsen
        </button>
      {/if}
      {#if view.phase === 'clue' && view.clue && view.clue.number < view.clue.total}
        <button class="btn" onclick={() => step('end_journey')} disabled={busy}>
          Avsluta resan nu
        </button>
      {/if}
      {#if view.round && view.phase !== 'scores'}
        <button class="btn" onclick={skip} disabled={busy}>Hoppa över omgången</button>
      {/if}
      <button class="btn danger" onclick={stop} disabled={busy}>
        {view.phase === 'finished' ? 'Stäng spelet' : 'Avsluta spelet'}
      </button>
    </div>
  </section>

  <aside>
    <section class="paper">
      <h2>Lag</h2>
      {#if !view.teams.length}<p>Inga lag har gått med ännu.</p>{/if}
      <ul class="teams">
        {#each view.teams as t (t.id)}
          <li>
            <TeamTag team={t}>
              <b class="score" data-testid="score">{t.score}</b>
            </TeamTag>
            {#if !t.connected}
              <small>
                {view.phones[t.id] ? 'Telefonen är inte ansluten' : 'Väntar på ny telefon'}
              </small>
            {/if}
            <div>
              <button
                class="btn small"
                aria-label="Minus ett poäng till {t.name}"
                onclick={() => adjust(t.id, -1)}
                disabled={busy}
              >
                −1
              </button>
              <button
                class="btn small"
                aria-label="Plus ett poäng till {t.name}"
                onclick={() => adjust(t.id, 1)}
                disabled={busy}
              >
                +1
              </button>
              <button class="btn small" onclick={() => releasePhone(t.id)} disabled={busy}>
                Byt telefon
              </button>
              <button class="btn small danger" onclick={() => removeTeam(t.id)} disabled={busy}>
                Ta bort
              </button>
            </div>
          </li>
        {/each}
      </ul>
    </section>

    <section class="paper">
      <h2>Anslutning</h2>
      <p>{view.tv_count ? 'Tv-vyn är öppen.' : 'Tv-vyn är inte öppen. Öppna den från menyn.'}</p>
      {#if view.join_url}
        <p>Telefoner: <b>{view.join_url.replace(/\/play.*$/, '')}</b> · PIN <b>{view.pin}</b></p>
      {:else}
        <p class="error">Ange datorns adress på wifi-nätet, annars visas ingen QR-kod.</p>
      {/if}
      {#if editAddress || !view.join_url}
        <form onsubmit={saveAddress}>
          <label class="field">
            Adress för telefonerna
            <input bind:value={address} placeholder="192.168.1.20:8000" autocomplete="off" />
            <small>På Mac: Systeminställningar, Wi-Fi, Detaljer.</small>
          </label>
          <button class="btn" disabled={busy}>Spara adressen</button>
        </form>
      {:else}
        <button
          class="btn small"
          onclick={() => {
            address = view.base_url ?? '';
            editAddress = true;
          }}
        >
          Ändra adressen
        </button>
      {/if}
    </section>

    <section class="paper">
      <h2>Omgångar</h2>
      <ol class="rounds">
        {#each view.rounds as round, i (i)}
          <li class:current={view.round?.number === i + 1}>
            {roundTitle(round)}{#if round.answer}&nbsp;· {round.answer}{/if}
          </li>
        {/each}
      </ol>
    </section>
  </aside>
</div>

<style>
  .layout {
    display: grid;
    gap: 1rem;
    align-items: start;
  }

  @media (min-width: 60rem) {
    .layout {
      grid-template-columns: minmax(0, 1fr) 23rem;
    }
  }

  aside {
    display: grid;
    gap: 1rem;
  }

  section {
    padding: 1.2rem;
  }

  h2 {
    margin: 0.4rem 0;
    font-size: 1.2rem;
  }

  .now {
    display: grid;
    gap: 0.8rem;
  }

  .where {
    font-weight: 600;
    color: var(--ink-soft);
  }

  .pin strong {
    font-family: var(--display);
    font-weight: 400;
    font-size: 2rem;
    color: var(--red);
  }

  .answer {
    padding: 0.6rem 0.9rem;
    background: var(--green);
    border-radius: 4px;
    color: var(--paper);
    font-size: 1.15rem;
  }

  .answer small {
    display: block;
  }

  ul,
  ol {
    margin: 0;
    padding: 0;
    list-style: none;
  }

  .clues li {
    display: flex;
    align-items: center;
    gap: 0.8rem;
    padding: 0.45rem 0.6rem;
    border-top: 1px solid #d3bd8e;
  }

  .clues b {
    flex: none;
    width: 2rem;
    font-family: var(--display);
    font-weight: 400;
    font-size: 1.2rem;
    text-align: right;
  }

  .clues img {
    width: 4rem;
    height: 3rem;
    object-fit: contain;
  }

  .clues .past {
    color: var(--ink-soft);
  }

  .clues .current,
  .rounds .current {
    background: #e7c987;
    font-weight: 600;
  }

  .question {
    font-size: 1.25rem;
    font-weight: 600;
  }

  .music {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem 1rem;
    padding: 0.8rem;
    border: 1px dashed var(--brass-dark);
    border-radius: 5px;
  }

  .music p {
    flex-basis: 100%;
  }

  .music a:not(.btn) {
    color: var(--green-light);
  }

  .attempts li {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem 0.8rem;
    padding: 0.45rem 0;
    border-top: 1px solid #d3bd8e;
  }

  .text {
    flex: 1;
    min-width: 8rem;
    font-size: 1.15rem;
    overflow-wrap: anywhere;
  }

  .verdict {
    display: flex;
  }

  .verdict button {
    min-width: 4rem;
    min-height: 44px;
    border: 1px solid #a58a57;
    background: #fffaf0;
  }

  .verdict button:first-child {
    border-radius: 5px 0 0 5px;
  }

  .verdict button:last-child {
    border-left: 0;
    border-radius: 0 5px 5px 0;
  }

  .verdict .on {
    background: var(--ok);
    color: #fff;
    font-weight: 700;
  }

  .verdict .no.on {
    background: var(--red);
  }

  .actions {
    position: sticky;
    bottom: 0;
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin: 0 -0.7rem -0.7rem;
    padding: 0.7rem;
    border-top: 1px solid #c7ad79;
    background: var(--paper);
  }

  .next {
    flex: 1 1 100%;
    min-height: 58px;
    font-size: 1.25rem;
  }

  .actions .btn:not(.next) {
    padding-inline: 0.7em;
  }

  .actions .danger {
    margin-left: auto;
  }

  .teams li {
    display: grid;
    gap: 0.35rem;
    padding: 0.5rem 0;
    border-top: 1px solid #d3bd8e;
  }

  .teams li div {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
  }

  .score {
    margin-left: auto;
    font-size: 1.2rem;
  }

  form {
    display: grid;
    gap: 0.6rem;
    margin-top: 0.6rem;
  }

  .rounds {
    counter-reset: round;
  }

  .rounds li {
    counter-increment: round;
    padding: 0.25rem 0.4rem;
  }

  .rounds li::before {
    content: counter(round) '. ';
  }
</style>
