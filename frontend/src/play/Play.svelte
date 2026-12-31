<script lang="ts">
  import { onMount } from 'svelte';
  import { api, message } from '../lib/api';
  import Countdown from '../lib/Countdown.svelte';
  import { HORNS, KIND, ranking, roundTitle, TEAM_COLORS } from '../lib/labels';
  import { LiveConnection } from '../lib/live.svelte';
  import type { Horn, PlayView } from '../lib/types';

  const STORED = 'sparet-team';
  const read = () => {
    try {
      return localStorage.getItem(STORED);
    } catch {
      return null; // private browsing with storage blocked
    }
  };

  let pin = $state(new URLSearchParams(location.search).get('pin') ?? '');
  let name = $state('');
  let texts = $state<string[]>([]); // one for each question asked now
  let error = $state('');
  let busy = $state(false);
  let live = $state.raw<LiveConnection<PlayView> | null>(null);

  const view = $derived(live?.view ?? null);
  const me = $derived(view?.teams.find((team) => team.id === view.you));
  const braking = $derived(view?.phase === 'braked' && view.braked === view.you);
  const others = $derived(view?.teams.find((team) => team.id === view.braked));
  const parts = $derived(view?.question?.parts ?? []);
  const several = $derived(parts.length > 1);
  const answering = $derived(braking || (view?.phase === 'question' && view.your_answers === null));

  function connect(token: string) {
    live?.close();
    live = new LiveConnection<PlayView>('team', token);
  }

  onMount(() => {
    const token = read();
    if (token) connect(token);
    return () => live?.close();
  });

  // A new question starts with an empty field and no old error.
  let lastStep: string | undefined;
  $effect(() => {
    if (view?.step === lastStep) return;
    lastStep = view?.step;
    texts = [];
    error = '';
  });

  async function attempt(action: () => Promise<unknown>) {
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

  const join = (event: SubmitEvent) => {
    event.preventDefault();
    void attempt(async () => {
      const { token } = await api<{ token: string }>('POST', '/join', { pin, name });
      try {
        localStorage.setItem(STORED, token);
      } catch {
        // Still works until the page is reloaded.
      }
      connect(token);
    });
  };

  const brake = () =>
    attempt(async () => {
      await live!.send('brake');
      navigator.vibrate?.(120);
    });

  const chooseHorn = (horn: Horn) => attempt(() => live!.send('horn', { horn }));

  const answer = (event?: SubmitEvent) => {
    event?.preventDefault();
    const filled = Array.from({ length: Math.max(1, parts.length) }, (_, i) => texts[i] ?? '');
    if (filled.some((text) => text.trim())) {
      void attempt(() => live!.send('answer', { step: view!.step, texts: filled }));
    }
  };

  // Enter goes to the next field, so nobody locks their answers halfway by mistake.
  const toNext = (event: KeyboardEvent) => {
    const fields = [...(event.currentTarget as HTMLFormElement).querySelectorAll('input')];
    const next = fields[fields.indexOf(event.target as HTMLInputElement) + 1];
    if (event.key !== 'Enter' || !next) return;
    event.preventDefault();
    next.focus();
  };

  const focus = (element: HTMLInputElement) => element.focus();
</script>

<svelte:head><title>{me ? `${me.name} – ` : ''}På spåret hemma</title></svelte:head>

<main>
  {#if live && live.view === undefined}
    <p class="wait">Ansluter …</p>
  {:else if !view}
    <form class="paper join" onsubmit={join}>
      <h1>Stig ombord</h1>
      <p>En telefon per lag.</p>
      <label class="field">
        PIN-kod på tv:n
        <input
          bind:value={pin}
          inputmode="numeric"
          autocomplete="off"
          maxlength="4"
          required
          class="pin"
        />
      </label>
      <label class="field">
        Lagets namn
        <input bind:value={name} maxlength="24" autocomplete="off" required />
      </label>
      {#if error}<p class="error" role="alert">{error}</p>{/if}
      <button class="btn primary" disabled={busy}>Gå med</button>
    </form>
  {:else if me}
    <header style:--team={TEAM_COLORS[me.color]}>
      <strong>{me.name}</strong>
      <span>{me.score} poäng</span>
    </header>

    <section data-phase={view.phase}>
      {#if view.phase === 'lobby'}
        <div class="paper card">
          <h1>Ni är med!</h1>
          <p>Avgång när spelledaren startar. Håll ett öga på tv:n.</p>
        </div>
      {:else if view.phase === 'intro' && view.round}
        <div class="paper card">
          <p>{KIND[view.round.kind].name}</p>
          <h1>{roundTitle(view.round)}</h1>
        </div>
      {:else if view.reveal}
        {#each view.reveal as reveal, i (i)}
          {@const result = reveal.results.find((r) => r.team_id === view.you)}
          <div class="paper card">
            <p>{several ? parts[i].text : 'Rätt svar'}</p>
            <h1>{reveal.answer}</h1>
            {#if result}
              <p class="verdict" class:right={result.correct}>
                {result.correct ? `Rätt! +${result.points} poäng` : 'Tyvärr, 0 poäng'}
              </p>
              <p>Ni svarade: {result.text}</p>
            {:else}
              <p>Ni lämnade inget svar.</p>
            {/if}
          </div>
        {/each}
      {:else if view.phase === 'scores' || view.phase === 'finished'}
        <div class="paper card">
          <h1>{view.phase === 'finished' ? 'Slutstation' : 'Ställningen'}</h1>
          <ol>
            {#each ranking(view.teams) as team (team.id)}
              <li class:mine={team.id === view.you}>
                <span>{team.place}.</span><span>{team.name}</span><strong>{team.score}</strong>
              </li>
            {/each}
          </ol>
        </div>
      {:else}
        {#if view.clue}
          <div class="paper card question">
            {#if view.deadline}
              <div class="clock">
                {#key view.deadline}<Countdown deadline={view.deadline} now={live!.now} />{/key}
              </div>
            {/if}
            <p class="worth">{view.clue.points} poäng</p>
            {#if view.clue.image}<img src={view.clue.image} alt="Ledtråd" />{/if}
            {#if view.clue.text}<p>{view.clue.text}</p>{/if}
          </div>
        {:else if view.question}
          <div class="paper card question">
            {#if view.deadline}
              <div class="clock">
                {#key view.deadline}
                  <Countdown deadline={view.deadline} now={live!.now} onzero={() => answer()} />
                {/key}
              </div>
            {/if}
            <p class="worth">
              Fråga {view.question.number} · {parts.reduce((sum, part) => sum + part.points, 0)} poäng
            </p>
            {#if !several}
              <p>{parts[0].text}</p>
            {:else if answering}
              <p>Svara på det ni kan. Ni låser allt på en gång.</p>
            {:else}
              <ol class="parts">
                {#each parts as part, i (i)}<li>{part.text}</li>{/each}
              </ol>
            {/if}
          </div>
        {/if}

        {#if answering}
          <!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
          <form class="answer" onsubmit={answer} onkeydown={toNext}>
            {#each several ? parts : [null] as part, i (i)}
              <label class="field">
                {part ? `${part.text} (${part.points} p)` : 'Ert svar'}
                <input
                  bind:value={texts[i]}
                  {@attach i === 0 && focus}
                  maxlength="120"
                  autocomplete="off"
                  autocorrect="off"
                  spellcheck="false"
                  enterkeyhint={i + 1 < parts.length ? 'next' : 'send'}
                  required={!several}
                />
              </label>
            {/each}
            <button
              class="btn primary"
              disabled={busy || (several && !texts.some((text) => text?.trim()))}
            >
              {several ? 'Lås svaren' : 'Lås svaret'}
            </button>
          </form>
        {:else if view.your_answers}
          <div class="locked" role="status">
            <span>{several ? 'Era svar är låsta' : 'Ert svar är låst'}</span>
            {#each view.your_answers as text, i (i)}<strong>{text || '–'}</strong>{/each}
          </div>
        {:else if view.phase === 'clue'}
          <button class="brake" onclick={brake} disabled={busy}>
            <span class="chain"></span>
            <span class="handle">Dra i bromsen</span>
          </button>
        {:else if others}
          <p class="wait" role="status">{others.name} har bromsat. Tåget står still.</p>
        {:else}
          <p class="wait" role="status">Svaren är inne. Invänta facit.</p>
        {/if}
      {/if}
      {#if view.phase === 'lobby' || view.phase === 'scores'}
        <div class="paper card horns" role="group" aria-labelledby="horns">
          <h2 id="horns">Ert horn</h2>
          <p>Det hörs på tv:n när ni bromsar.</p>
          <div>
            {#each Object.entries(HORNS) as [horn, label] (horn)}
              <button
                class="btn"
                class:primary={me.horn === horn}
                aria-pressed={me.horn === horn}
                onclick={() => chooseHorn(horn as Horn)}
                disabled={busy}
              >
                {label}
              </button>
            {/each}
          </div>
        </div>
      {/if}
      {#if error}<p class="error" role="alert">{error}</p>{/if}
    </section>
  {/if}
  {#if live?.status === 'lost'}<p class="lost" role="status">Återansluter …</p>{/if}
</main>

<style>
  main {
    display: flex;
    flex-direction: column;
    max-width: 34rem;
    min-height: 100dvh;
    margin: auto;
    padding: 0 max(1rem, env(safe-area-inset-right)) max(1rem, env(safe-area-inset-bottom))
      max(1rem, env(safe-area-inset-left));
  }

  .join {
    display: grid;
    gap: 1rem;
    margin: auto 0;
    padding: 1.6rem 1.4rem;
  }

  .join .pin {
    font-family: var(--display);
    font-size: 1.8rem;
    letter-spacing: 0.2em;
    text-align: center;
  }

  header {
    display: flex;
    justify-content: space-between;
    gap: 1rem;
    margin: 0 -1rem;
    padding: max(0.7rem, env(safe-area-inset-top)) 1rem 0.6rem;
    border-bottom: 5px solid var(--team);
    background: var(--green-dark);
    color: var(--paper);
    font-size: 1.1rem;
  }

  header strong {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  header span {
    flex: none;
  }

  section {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 1rem;
    padding-top: 1rem;
  }

  .card {
    padding: 1.2rem;
    text-align: center;
    font-size: 1.1rem;
  }

  .card h1 {
    margin: 0.2rem 0 0.5rem;
  }

  .horns h2 {
    font-size: 1.3rem;
  }

  .horns div {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 0.5rem;
    margin-top: 0.7rem;
  }

  .horns .btn:disabled {
    opacity: 1; /* only for a moment, and a flicker looks broken */
  }

  .question {
    text-align: left;
  }

  .question img {
    display: block;
    max-width: 100%;
    max-height: 30dvh;
    margin: 0.4rem auto;
  }

  .worth {
    color: var(--red-dark);
    font-weight: 700;
  }

  .clock {
    float: right;
    margin-left: 0.8rem;
    font-size: 1.2rem;
  }

  .verdict {
    margin: 0.4rem 0;
    color: var(--red);
    font-size: 1.3rem;
    font-weight: 700;
  }

  .verdict.right {
    color: var(--ok);
  }

  ol {
    margin: 0;
    padding: 0;
    list-style: none;
    text-align: left;
  }

  .parts {
    display: grid;
    gap: 0.4rem;
    padding-left: 1.3rem;
    list-style: decimal;
  }

  li:not(.parts li) {
    display: grid;
    grid-template-columns: 2rem 1fr auto;
    padding: 0.35rem 0.5rem;
    border-top: 1px solid #cdb685;
  }

  .mine {
    background: #e7c987;
    font-weight: 700;
  }

  .answer {
    display: grid;
    gap: 0.8rem;
    color: var(--paper);
  }

  .answer input {
    min-height: 56px;
    color: var(--ink);
    font-size: 1.3rem;
  }

  .answer .btn {
    min-height: 56px;
    font-size: 1.2rem;
  }

  .locked {
    display: grid;
    padding: 1rem;
    border: 2px solid var(--brass);
    border-radius: 6px;
    color: var(--paper);
    text-align: center;
    overflow-wrap: anywhere;
  }

  .locked strong {
    font-size: 1.5rem;
  }

  /* The emergency brake: a red handle on a chain */
  .brake {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: center;
    min-height: 15rem;
    max-height: 26rem;
    padding: 0;
    border: 0;
    background: none;
    -webkit-tap-highlight-color: transparent;
  }

  .chain {
    flex: 1;
    width: 14px;
    min-height: 3rem;
    background: radial-gradient(
        ellipse at center,
        transparent 32%,
        var(--brass) 34% 62%,
        transparent 64%
      )
      center / 14px 24px repeat-y;
    transition: flex-grow 0.12s;
  }

  .handle {
    display: grid;
    place-items: center;
    width: 100%;
    height: 9rem;
    border: 4px solid var(--red-dark);
    border-radius: 1.2rem 1.2rem 4rem 4rem;
    background: linear-gradient(#d24a34, var(--red) 60%, var(--red-dark));
    box-shadow:
      inset 0 3px #f08c78,
      0 10px 20px #0007;
    color: #fff5dd;
    font-family: var(--display);
    font-size: 1.8rem;
    transition: translate 0.12s;
  }

  .brake:active .handle {
    translate: 0 14px;
  }

  .wait {
    margin: auto;
    padding: 1rem;
    color: var(--paper);
    font-size: 1.2rem;
    text-align: center;
  }

  .lost {
    position: fixed;
    inset: auto 1rem 1rem;
    padding: 0.5rem;
    border-radius: 5px;
    background: var(--red);
    color: var(--paper);
    text-align: center;
  }
</style>
