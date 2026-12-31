<script lang="ts">
  import { onMount } from 'svelte';
  import { api, message } from '../lib/api';
  import { KIND, THEMES } from '../lib/labels';
  import type { Game, GameSummary, RoundKind } from '../lib/types';
  import AnswerFields from './AnswerFields.svelte';
  import AnswerTime from './AnswerTime.svelte';
  import FilePicker from './FilePicker.svelte';
  import MusicFields from './MusicFields.svelte';
  import QuestionEditor from './QuestionEditor.svelte';
  import {
    isJourney,
    MAX_PARTS,
    move,
    newQuestion,
    newRound,
    removeQuestion,
    songs,
  } from './rounds';

  let { id, unsaved = $bindable() }: { id: string; unsaved: boolean } = $props();

  let game = $state<Game | null>(null);
  let saved = $state('');
  let problems = $state<string[] | null>(null);
  let error = $state('');
  let busy = $state(false);
  let open = $state<string | null>(null);

  $effect(() => {
    unsaved = game !== null && JSON.stringify(game) !== saved;
  });

  onMount(async () => {
    try {
      const loaded = await api<Game>('GET', `/games/${id}`);
      saved = JSON.stringify(loaded);
      game = loaded;
      open = loaded.rounds[0]?.id ?? null;
    } catch (e) {
      error = message(e);
    }
  });

  async function save(event: SubmitEvent) {
    event.preventDefault();
    if (!game) return;
    busy = true;
    error = '';
    const sent = JSON.stringify(game);
    try {
      problems = (await api<GameSummary>('PUT', `/games/${id}`, JSON.parse(sent))).problems;
      saved = sent;
    } catch (e) {
      error = message(e);
    } finally {
      busy = false;
    }
  }

  function add(kind: RoundKind) {
    const round = newRound(kind);
    game!.rounds.push(round);
    open = round.id;
  }

  function remove(index: number) {
    if (confirm(`Ta bort omgång ${index + 1}?`)) game!.rounds.splice(index, 1);
  }
</script>

{#if error && !game}<p class="error" role="alert">{error}</p>{/if}
{#if game}
  <form onsubmit={save}>
    <section class="paper">
      <label class="field">
        Spelets namn
        <input bind:value={game.title} maxlength="200" required />
      </label>
      <label class="field">
        Tema
        <select bind:value={game.theme}>
          {#each Object.entries(THEMES) as [theme, label] (theme)}
            <option value={theme}>{label}</option>
          {/each}
        </select>
        <small>Hur det ser ut och låter på tv:n.</small>
      </label>
    </section>

    {#each game.rounds as round, index (round.id)}
      <section class="paper round" aria-label="Omgång {index + 1}">
        <div class="head">
          <button
            type="button"
            class="toggle"
            aria-expanded={open === round.id}
            onclick={() => (open = open === round.id ? null : round.id)}
          >
            <span>{index + 1}. {KIND[round.kind].name}</span>
            <small>{isJourney(round) ? round.answer : `${round.questions.length} frågor`}</small>
          </button>
          <button
            type="button"
            class="btn small"
            aria-label="Flytta upp omgång {index + 1}"
            disabled={index === 0}
            onclick={() => move(game!.rounds, index, -1)}
          >
            ↑
          </button>
          <button
            type="button"
            class="btn small"
            aria-label="Flytta ner omgång {index + 1}"
            disabled={index === game.rounds.length - 1}
            onclick={() => move(game!.rounds, index, 1)}
          >
            ↓
          </button>
          <button type="button" class="btn small danger" onclick={() => remove(index)}>
            Ta bort
          </button>
        </div>

        {#if open === round.id}
          <label class="field">
            Rubrik på tv:n
            <input
              bind:value={round.title}
              maxlength="200"
              placeholder={KIND[round.kind].headline}
            />
            <small>Avslöja inte svaret här.</small>
          </label>

          {#if isJourney(round)}
            <AnswerFields bind:answer={round.answer} bind:accepted={round.accepted} />
            <AnswerTime bind:seconds={round.seconds} label="Tid per ledtråd" />
            {#each round.clues as clue, i (i)}
              <fieldset>
                <legend>Ledtråd {i + 1}</legend>
                <label class="field points">
                  Poäng
                  <input type="number" bind:value={clue.points} min="0" max="100" required />
                </label>
                <label class="field text">
                  Text
                  <textarea bind:value={clue.text} rows="2" maxlength="1000"></textarea>
                </label>
                <FilePicker bind:value={clue.image} kind="image" label="Bild" />
                {#if round.clues.length > 1}
                  <button
                    type="button"
                    class="btn small danger"
                    onclick={() => round.clues.splice(i, 1)}
                  >
                    Ta bort ledtråd {i + 1}
                  </button>
                {/if}
              </fieldset>
            {/each}
            {#if round.clues.length < 5}
              <button
                type="button"
                class="btn"
                onclick={() => {
                  const last = round.clues.at(-1)!.points;
                  round.clues.push({ points: Math.max(0, last - 1), text: '', image: null });
                }}
              >
                Lägg till ledtråd
              </button>
            {/if}
            <label class="field">
              Fakta som visas med svaret
              <textarea bind:value={round.fact} rows="2" maxlength="1000"></textarea>
            </label>
            <div class="field">
              Bild som visas med svaret
              <FilePicker bind:value={round.image} kind="image" label="Bild" />
            </div>
          {:else if round.kind === 'questions'}
            {#each round.questions as question, i (question.id)}
              <fieldset class="question">
                <legend>Fråga {i + 1}</legend>
                <QuestionEditor bind:question={round.questions[i]} timed />
                <div class="row">
                  <button
                    type="button"
                    class="btn small"
                    disabled={i === 0}
                    onclick={() => move(round.questions, i, -1)}
                  >
                    Flytta upp
                  </button>
                  <button
                    type="button"
                    class="btn small danger"
                    onclick={() => round.questions.splice(i, 1)}
                  >
                    Ta bort fråga {i + 1}
                  </button>
                </div>
              </fieldset>
            {/each}
            {#if round.questions.length < 30}
              <button type="button" class="btn" onclick={() => round.questions.push(newQuestion())}>
                Lägg till fråga
              </button>
            {/if}
          {:else}
            {#each songs(round.questions) as song, i (song[0].id)}
              {@const first = round.questions.indexOf(song[0])}
              <fieldset class="question">
                <legend>Låt {i + 1}</legend>
                <MusicFields bind:question={round.questions[first]} />
                {#each song as question, part (question.id)}
                  <fieldset class="question">
                    <legend>Delfråga {part + 1}</legend>
                    <QuestionEditor bind:question={round.questions[first + part]} timed={false} />
                    {#if song.length > 1}
                      <div class="row">
                        <button
                          type="button"
                          class="btn small danger"
                          onclick={() => removeQuestion(round.questions, first + part)}
                        >
                          Ta bort delfråga {part + 1}
                        </button>
                      </div>
                    {/if}
                  </fieldset>
                {/each}
                <div class="row">
                  {#if song.length < MAX_PARTS && round.questions.length < 30}
                    <button
                      type="button"
                      class="btn small"
                      onclick={() =>
                        round.questions.splice(first + song.length, 0, {
                          ...newQuestion(),
                          points: 1,
                          same_song: true,
                        })}
                    >
                      Lägg till delfråga
                    </button>
                  {/if}
                  <button
                    type="button"
                    class="btn small"
                    disabled={i === 0}
                    onclick={() => {
                      const list = songs(round.questions);
                      move(list, i, -1);
                      // A first question with the flag would be swallowed by the song before it.
                      for (const [head] of list) head.same_song = false;
                      round.questions = list.flat();
                    }}
                  >
                    Flytta upp
                  </button>
                  <button
                    type="button"
                    class="btn small danger"
                    onclick={() => round.questions.splice(first, song.length)}
                  >
                    Ta bort låt {i + 1}
                  </button>
                </div>
              </fieldset>
            {/each}
            {#if round.questions.length < 30}
              <button type="button" class="btn" onclick={() => round.questions.push(newQuestion())}>
                Lägg till låt
              </button>
            {/if}
          {/if}
        {/if}
      </section>
    {/each}

    <section class="paper add">
      <h2>Lägg till omgång</h2>
      <div class="row">
        <button type="button" class="btn" onclick={() => add('city')}>Resa</button>
        <button type="button" class="btn" onclick={() => add('questions')}>Frågor</button>
        <button type="button" class="btn" onclick={() => add('music')}>Musik</button>
        <button type="button" class="btn" onclick={() => add('person')}>Vem där?</button>
      </div>
    </section>

    <div class="paper save">
      <button class="btn primary" disabled={busy || !unsaved}>Spara</button>
      <span role="status">
        {#if unsaved}
          Osparade ändringar
        {:else if problems?.length}
          Sparat. {problems.length === 1 ? '1 sak' : `${problems.length} saker`} kvar innan spelet kan
          startas.
        {:else if problems}
          Sparat. Spelet är klart att starta.
        {:else}
          Inga ändringar
        {/if}
      </span>
      {#if error}<p class="error" role="alert">{error}</p>{/if}
      {#if !unsaved && problems?.length}
        <ul>
          {#each problems.slice(0, 5) as problem (problem)}<li>{problem}</li>{/each}
          {#if problems.length > 5}<li>… och {problems.length - 5} till.</li>{/if}
        </ul>
      {/if}
    </div>
  </form>
{/if}

<style>
  form {
    display: grid;
    gap: 1rem;
    max-width: 52rem;
    margin: auto;
  }

  section,
  fieldset {
    display: grid;
    gap: 0.9rem;
    min-width: 0;
    padding: 1rem 1.2rem;
  }

  fieldset {
    margin: 0;
    border: 1px solid #c7ad79;
    border-radius: 5px;
  }

  fieldset:not(.question) {
    grid-template-columns: 5.5rem minmax(0, 1fr);
  }

  fieldset:not(.question) > :global(:not(.points, .text, legend)) {
    grid-column: 2;
    justify-self: start;
  }

  legend {
    padding: 0 0.4rem;
    font-weight: 700;
  }

  h2 {
    font-size: 1.2rem;
  }

  .head,
  .row,
  .save {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
  }

  .toggle {
    flex: 1 1 12rem;
    display: flex;
    align-items: baseline;
    gap: 0.8rem;
    min-height: 44px;
    padding: 0;
    border: 0;
    background: none;
    text-align: left;
  }

  .toggle span {
    font-family: var(--display);
    font-size: 1.2rem;
  }

  .toggle::before {
    content: '▸';
  }

  .toggle[aria-expanded='true']::before {
    content: '▾';
  }

  .save {
    position: sticky;
    bottom: 0.5rem;
    padding: 0.8rem 1.2rem;
  }

  .save ul {
    flex-basis: 100%;
    margin: 0;
    padding-left: 1.2rem;
  }
</style>
