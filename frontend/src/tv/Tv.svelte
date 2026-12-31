<script lang="ts">
  import { onMount, untrack } from 'svelte';
  import Countdown from '../lib/Countdown.svelte';
  import { KIND, ranking, roundTitle, TEAM_COLORS } from '../lib/labels';
  import { LiveConnection } from '../lib/live.svelte';
  import TeamTag from '../lib/TeamTag.svelte';
  import type { Horn, TvView } from '../lib/types';
  import Fireworks from './Fireworks.svelte';
  import { Sound } from './sound';
  import { LOOKS } from './themes';
  import TrainScene from './TrainScene.svelte';

  const live = new LiveConnection<TvView>('tv');
  const sound = new Sound();

  let started = $state(false);
  let muted = $state(false);
  let clip: HTMLAudioElement;

  const view = $derived(live.view ?? null);
  const braker = $derived(view?.teams.find((team) => team.id === view.braked));
  const moving = $derived(
    !view || ['lobby', 'intro', 'clue', 'scores', 'finished'].includes(view.phase),
  );
  const dusk = $derived(view?.clue ? (view.clue.number - 1) / Math.max(1, view.clue.total - 1) : 0);
  const teamName = (id: string) => view?.teams.find((team) => team.id === id);
  const points = $derived(view?.question?.parts.reduce((sum, part) => sum + part.points, 0) ?? 0);
  const crowded = $derived((view?.teams.length ?? 0) > 5);
  const phase = $derived(view?.phase);
  const step = $derived(view?.step);
  const look = $derived(LOOKS[view?.theme ?? 'standard']);
  const someoneRight = $derived(
    view?.reveal?.some((part) => part.results.some((result) => result.correct)) ?? false,
  );
  // Only once the answer is out, so the rockets never give anything away.
  const show = $derived.by(() => {
    if (!look.fireworks) return null;
    if (phase === 'finished') return 'finale';
    const journey = view?.round?.kind === 'city' || view?.round?.kind === 'person';
    if (phase !== 'reveal' || !journey) return null;
    return someoneRight ? 'trip' : 'fizzle';
  });

  onMount(() => {
    // Everything on this screen is sized in rem, so it fills any TV the same way.
    document.documentElement.classList.add('tv');
    return () => live.close();
  });

  let heard: string | undefined;
  $effect(() => {
    const now = step;
    if (!started || now === heard) return;
    const first = heard === undefined;
    heard = now;
    if (first) return;
    untrack(() => {
      if (phase === 'intro') sound.whistle();
      else if (phase === 'braked' && braker) sound.horn(braker.horn);
      else if (phase === 'question') {
        if (!view?.audio) sound.bell(); // the clip starts now
      } else if (phase === 'clue' || phase === 'judging') sound.bell();
      else if (phase === 'reveal' && !someoneRight) sound.horn('trombone');
      else if (phase === 'reveal' || phase === 'finished') sound.fanfare();
    });
  });

  // When a team joins or picks another horn, everyone gets to hear it.
  let horns: Record<string, Horn> | undefined;
  $effect(() => {
    const now = Object.fromEntries((view?.teams ?? []).map((team) => [team.id, team.horn]));
    const before = horns;
    horns = now;
    if (!before || !started || (phase !== 'lobby' && phase !== 'scores')) return;
    const changed = Object.keys(now).find((id) => now[id] !== before[id]);
    if (changed) sound.horn(now[changed]);
  });

  const audio = $derived(view?.audio ?? null);
  const run = $derived(audio?.run);
  $effect(() => {
    if (!started || run === undefined) {
      clip?.pause();
      return;
    }
    untrack(() => {
      const { src, start } = audio!;
      clip.src = src;
      clip.onloadedmetadata = () => {
        clip.currentTime = start < clip.duration ? start : 0;
        void clip.play().catch(() => (started = false));
      };
      clip.load();
    });
  });

  async function start() {
    await sound.enable().catch(() => {});
    started = true;
    document.documentElement.requestFullscreen?.().catch(() => {});
  }

  function toggleSound() {
    muted = !muted;
    sound.muted = muted;
  }
</script>

<svelte:head><title>På spåret hemma – TV</title></svelte:head>

<audio bind:this={clip!} {muted}></audio>

<main data-phase={phase ?? 'idle'} data-theme={view?.theme} class:crowded>
  <TrainScene
    {moving}
    {dusk}
    {look}
    onchuff={(strong) => phase !== 'question' && sound.chuff(strong)}
  />

  <Fireworks {show} onbang={(what) => sound.rocket(what)} />

  {#if view?.round && view.phase !== 'scores'}
    <header class="sign">
      <span>Omgång {view.round.number} av {view.round.total}</span>
      <strong>{roundTitle(view.round)}</strong>
    </header>
  {/if}

  <section class="stage">
    {#if !view}
      <div class="enamel big rise">
        <h1>På spåret hemma</h1>
        <p>
          {live.status === 'open' ? 'Tåget står inne. Väntar på spelledaren.' : 'Ansluter …'}
        </p>
      </div>
    {:else if view.phase === 'lobby'}
      <div class="lobby rise">
        <div class="enamel">
          <p>Stig ombord!</p>
          <h1>{view.game_title}</h1>
        </div>
        <div class="paper ticket">
          {#if view.join_url}
            <img
              src="/api/qr.svg?{encodeURIComponent(view.join_url)}"
              alt="QR-kod för att gå med"
            />
          {/if}
          <div>
            <p>
              {view.join_url ? 'Skanna koden, eller gå till' : 'Spelledaren ställer in adressen'}
            </p>
            {#if view.join_url}<strong class="url">
                {view.join_url.replace(/^https?:\/\/|\/play.*$/g, '')}
              </strong>{/if}
            <p>PIN-kod</p>
            <strong class="pin" data-testid="pin">{view.pin}</strong>
          </div>
        </div>
      </div>
    {:else if view.phase === 'intro' && view.round}
      <div class="enamel big rise">
        <p>{KIND[view.round.kind].name}</p>
        <h1>{roundTitle(view.round)}</h1>
      </div>
    {:else if view.clue && view.phase !== 'reveal'}
      {#key view.clue.number}
        <div class="clue rise" class:picture={view.clue.image}>
          <div class="points" data-testid="points">
            <strong>{view.clue.points}</strong><span>poäng</span>
          </div>
          <div class="paper telegram">
            {#if view.clue.image}<img src={view.clue.image} alt="Ledtråd" />{/if}
            {#if view.clue.text}
              <p class:long={view.clue.text.length > 180} data-testid="clue">{view.clue.text}</p>
            {/if}
          </div>
          {#if view.clue.seconds}
            <!-- Kept while the clock is stopped, so the clue doesn't jump. -->
            <div class="clock">
              {#if view.deadline}
                {#key view.deadline}<Countdown deadline={view.deadline} now={live.now} />{/key}
              {/if}
            </div>
          {/if}
        </div>
      {/key}
      {#if braker}
        <div class="stop" role="status">
          <strong>Broms!</strong>
          <span>{braker.name} svarar för {view.clue.points} poäng</span>
        </div>
      {:else if view.phase === 'judging'}
        <div class="stop calm" role="status">
          <strong>Framme snart</strong><span>Svaren kontrolleras</span>
        </div>
      {/if}
    {:else if view.question && view.phase !== 'reveal'}
      {@const parts = view.question.parts}
      <div class="clue rise" class:picture={parts.length === 1 && parts[0].image}>
        <div class="points">
          <strong>{points}</strong><span>poäng</span>
        </div>
        <div class="paper telegram">
          {#if parts.length === 1 && parts[0].image}<img
              src={parts[0].image}
              alt="Till frågan"
            />{/if}
          <div>
            <small>Fråga {view.question.number} av {view.question.total}</small>
            {#if parts.length === 1}
              <p class:long={parts[0].text.length > 180} data-testid="question">{parts[0].text}</p>
            {:else}
              <ol class="parts" class:many={parts.length > 3} data-testid="question">
                {#each parts as part, i (i)}
                  <li>
                    {#if part.image}<img src={part.image} alt="Till delfråga {i + 1}" />{/if}
                    <span>{part.text}</span>
                    <b>{part.points} p</b>
                  </li>
                {/each}
              </ol>
            {/if}
          </div>
        </div>
        <div class="clock">
          {#if view.phase === 'question' && view.deadline}
            {#key view.deadline}<Countdown deadline={view.deadline} now={live.now} />{/key}
          {:else if view.phase === 'question'}
            <span class="note">Svara nu!</span>
          {:else if view.phase === 'judging'}
            <span class="note">Tiden är ute</span>
          {/if}
        </div>
      </div>
    {:else if view.reveal && view.reveal.length > 1}
      <div class="reveal rise">
        <ol class="answers" class:compact={crowded || view.reveal.length > 3}>
          {#each view.reveal as part, i (i)}
            <li class="enamel">
              {#if part.image}<img src={part.image} alt={part.answer} />{/if}
              <div>
                <p>{view.question?.parts[i].text}</p>
                <h1 data-testid="answer">{part.answer}</h1>
                {#if part.fact}<small>{part.fact}</small>{/if}
              </div>
            </li>
          {/each}
        </ol>
        <!-- One line for each team, or ten teams with several answers wouldn't fit. -->
        <ul class="results">
          {#each view.teams.filter((team) => team.answered) as team (team.id)}
            {@const own = view.reveal.map((part) =>
              part.results.find((r) => r.team_id === team.id),
            )}
            <li>
              <TeamTag {team}>
                {#each own as result, i (i)}
                  <b class:right={result?.correct}>{result?.correct ? '✓' : result ? '✗' : '–'}</b>
                {/each}
                <span>+{own.reduce((sum, result) => sum + (result?.points ?? 0), 0)}</span>
              </TeamTag>
            </li>
          {/each}
        </ul>
      </div>
    {:else if view.reveal}
      {@const reveal = view.reveal[0]}
      <div class="reveal rise" class:picture={reveal.image}>
        <div class="enamel">
          <p>Rätt svar</p>
          <h1 data-testid="answer">{reveal.answer}</h1>
        </div>
        {#if reveal.image}<img class="photo" src={reveal.image} alt={reveal.answer} />{/if}
        {#if reveal.fact}<p class="paper fact">{reveal.fact}</p>{/if}
        <ul class="results">
          {#each reveal.results as result (result.team_id)}
            {@const team = teamName(result.team_id)}
            {#if team}
              <li>
                <TeamTag {team}>
                  <span class="guess">{result.text}</span>
                  <b class:right={result.correct}>
                    {result.correct ? `✓ +${result.points}` : '✗ 0'}
                  </b>
                </TeamTag>
              </li>
            {/if}
          {/each}
        </ul>
      </div>
    {:else if view.phase === 'scores' || view.phase === 'finished'}
      <div class="board rise" style:--teams={view.teams.length}>
        {#if view.phase === 'finished' && look.wish}<p class="wish">{look.wish}</p>{/if}
        <h1>{view.phase === 'finished' ? 'Slutstation' : 'Ställningen'}</h1>
        <ol data-testid="scoreboard">
          {#each ranking(view.teams) as team (team.id)}
            <li
              class:first={team.place === 1 && team.score > 0}
              style:--team={TEAM_COLORS[team.color]}
            >
              <span class="place">{team.place}</span>
              <span class="team">{team.name}</span>
              <strong>{team.score}</strong>
            </li>
          {/each}
        </ol>
      </div>
    {/if}
  </section>

  {#if view && view.phase !== 'scores' && view.phase !== 'finished' && !(crowded && view.phase === 'reveal')}
    <footer>
      {#each view.teams as team (team.id)}
        <div class="seat">
          <TeamTag {team} active={team.id === view.braked}>
            {#if view.phase === 'reveal' || !team.answered}
              {#if view.phase !== 'lobby'}<b>{team.score}</b>{/if}
            {:else}
              <b class="locked">{view.clue ? `Låst på ${team.locked_points}` : 'Svarat'}</b>
            {/if}
          </TeamTag>
        </div>
      {/each}
    </footer>
  {/if}

  {#if !started}
    <button class="start" onclick={start}>
      <span class="btn primary">Starta tv-vyn med ljud</span>
    </button>
  {:else}
    <button class="sound" onclick={toggleSound}>{muted ? 'Ljud på' : 'Ljud av'}</button>
  {/if}
  {#if live.status === 'lost'}<p class="lost" role="status">Återansluter …</p>{/if}
</main>

<style>
  :global(html.tv) {
    font-size: min(1.6667vw, 2.963vh);
    overflow: hidden;
  }

  main {
    position: relative;
    height: 100dvh;
    overflow: hidden;
    color: var(--ink);
  }

  .stage {
    position: absolute;
    /* Ends just above the train, so the cards don't hide it. */
    inset: 2.8rem 2rem 13rem;
    display: grid;
    place-items: safe center;
  }

  main:is([data-phase='scores'], [data-phase='finished']) .stage {
    inset: 1.4rem 2rem;
    align-items: start;
  }

  main[data-phase='reveal'] .stage {
    bottom: 4.5rem;
    align-items: start;
  }

  /* Every team's answer is listed then, so the tags at the bottom make room. */
  main.crowded[data-phase='reveal'] .stage {
    bottom: 0.8rem;
  }

  .sign {
    position: absolute;
    z-index: 1;
    top: 0;
    left: 50%;
    translate: -50% 0;
    display: flex;
    gap: 0.8em;
    align-items: baseline;
    max-width: 90%;
    padding: 0.35rem 1.4rem 0.45rem;
    border: 0.1rem solid var(--brass);
    border-top: 0;
    border-radius: 0 0 0.5rem 0.5rem;
    background: var(--green);
    color: var(--paper);
    font-size: 0.85rem;
    white-space: nowrap;
  }

  .sign strong {
    overflow: hidden;
    text-overflow: ellipsis;
  }

  /* Enamelled station sign */
  .enamel {
    padding: 1rem 2.6rem 1.2rem;
    border: 0.18rem solid var(--paper);
    border-radius: 0.6rem;
    outline: 0.35rem solid var(--green);
    background: linear-gradient(160deg, #ffffff1f, transparent 40%), var(--green);
    box-shadow: 0 0.8rem 2rem #0008;
    color: var(--paper);
    text-align: center;
  }

  .enamel h1 {
    font-size: 3.2rem;
    letter-spacing: 0.01em;
  }

  .enamel p {
    color: #eccd8b;
    font-size: 1.2rem;
    font-weight: 600;
  }

  .enamel.big h1 {
    font-size: 4.6rem;
  }

  .lobby {
    display: flex;
    align-items: center;
    gap: 3rem;
  }

  .lobby .enamel {
    max-width: 26rem;
  }

  .ticket {
    display: flex;
    gap: 1.6rem;
    align-items: center;
    padding: 1.2rem 1.8rem 1.2rem 1.2rem;
  }

  .ticket img {
    width: 12.5rem;
    height: 12.5rem;
  }

  .ticket p {
    font-size: 1rem;
  }

  .url {
    display: block;
    margin-bottom: 0.8rem;
    font-size: 1.35rem;
  }

  .pin {
    font-family: var(--display);
    font-weight: 400;
    font-size: 4.4rem;
    line-height: 1;
    color: var(--red);
    letter-spacing: 0.08em;
  }

  .clue {
    display: flex;
    align-items: center;
    gap: 2rem;
    width: 100%;
    max-width: 52rem;
    height: 100%;
  }

  .points {
    flex: none;
    display: grid;
    place-content: center;
    justify-items: center;
    width: 9rem;
    height: 9rem;
    border: 0.35rem solid var(--paper);
    border-radius: 50%;
    outline: 0.4rem solid var(--red-dark);
    background: radial-gradient(circle at 35% 25%, #c9442f, var(--red) 55%);
    box-shadow: 0 0.6rem 1.6rem #0007;
    color: var(--paper);
  }

  .points strong {
    font-family: var(--display);
    font-weight: 400;
    font-size: 4.6rem;
    line-height: 0.95;
  }

  .points span {
    font-size: 1rem;
    font-weight: 600;
  }

  .telegram {
    flex: 1;
    display: flex;
    align-items: center;
    gap: 1.6rem;
    min-width: 0;
    max-height: 100%;
    padding: 1.3rem 2rem;
    font-size: 1.95rem;
    font-weight: 600;
    line-height: 1.3;
  }

  .telegram small {
    font-size: 0.95rem;
    color: var(--ink-soft);
  }

  .telegram .long {
    font-size: 1.5rem;
  }

  .telegram img {
    max-width: 48%;
    max-height: 14rem;
    border: 0.35rem solid #fffaf0;
    box-shadow: 0 0.2rem 0.7rem #0006;
    object-fit: contain;
  }

  .telegram img:only-child {
    max-width: 100%;
    margin: auto;
  }

  .parts {
    display: grid;
    gap: 0.7rem;
    margin: 0.4rem 0 0;
    padding-left: 1.4em;
    font-size: 1.6rem;
  }

  .parts.many {
    gap: 0.4rem;
    font-size: 1.25rem;
  }

  .parts li::marker {
    color: var(--red);
  }

  .parts b {
    color: var(--red);
    font-size: 0.75em;
    white-space: nowrap;
  }

  .parts img {
    max-height: 4rem;
    margin-right: 0.5rem;
    vertical-align: middle;
  }

  .clock {
    flex: none;
    width: 7rem;
    text-align: center;
    font-size: 2.6rem;
  }

  .note {
    display: block;
    padding: 0.5rem;
    background: var(--green);
    border-radius: 0.3rem;
    color: var(--paper);
    font-size: 1.2rem;
    font-weight: 700;
  }

  .stop {
    position: absolute;
    bottom: -2.6rem;
    display: flex;
    align-items: baseline;
    gap: 1rem;
    padding: 0.5rem 1.8rem 0.7rem;
    border: 0.15rem solid var(--paper);
    border-radius: 0.4rem;
    background: var(--red);
    box-shadow: 0 0.5rem 1.4rem #0008;
    color: var(--paper);
    font-size: 1.5rem;
    font-weight: 600;
    animation: slam 0.3s ease-out;
  }

  .stop strong {
    font-family: var(--display);
    font-weight: 400;
    font-size: 2.3rem;
  }

  .stop.calm {
    background: var(--green);
  }

  .reveal {
    display: grid;
    gap: 1rem 2rem;
    justify-items: center;
    align-content: center;
    max-width: 54rem;
    max-height: 100%;
  }

  .reveal.picture {
    grid-template-columns: auto auto;
    align-items: center;
  }

  .reveal.picture > :is(.fact, .results) {
    grid-column: 1 / -1;
  }

  .answers {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 1rem 1.4rem;
    margin: 0;
    padding: 0.35rem;
    list-style: none;
  }

  .answers li {
    flex: 0 1 auto;
    display: flex;
    align-items: center;
    gap: 0.8rem;
    max-width: 25rem;
    padding: 0.6rem 1.4rem 0.8rem;
  }

  .answers h1 {
    font-size: 1.8rem;
  }

  .answers p {
    font-size: 0.95rem;
  }

  .answers small {
    font-size: 0.85rem;
  }

  .answers.compact {
    gap: 0.8rem 1rem;
  }

  .answers.compact li {
    max-width: 16.8rem;
    padding: 0.3rem 0.9rem 0.5rem;
  }

  .answers.compact h1 {
    font-size: 1.35rem;
  }

  .answers.compact :is(p, small) {
    font-size: 0.8rem;
    line-height: 1.2;
  }

  .answers img {
    max-width: 6rem;
    max-height: 6rem;
  }

  .photo {
    max-height: 11rem;
    max-width: 18rem;
    border: 0.35rem solid #fffaf0;
    box-shadow: 0 0.4rem 1.2rem #0007;
  }

  .fact {
    padding: 0.7rem 1.4rem;
    font-size: 1.15rem;
  }

  .results {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 0.5rem 0.8rem;
    margin: 0;
    padding: 0;
    list-style: none;
    font-size: 1.05rem;
  }

  .results li {
    max-width: 25rem;
  }

  .guess {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    font-weight: 400;
  }

  .results b {
    white-space: nowrap;
    color: var(--red);
  }

  .results b.right {
    color: var(--ok);
  }

  /* Departure board. The rows are as tall as the number of teams allows: up to six stay above the
     train, and ten still fit on the screen. */
  .board {
    --row: clamp(2.45rem, calc(16rem / var(--teams)), 4.6rem);
    width: 46rem;
    max-height: 100%;
    padding: 0.5rem 1.2rem 0.9rem;
    border: 0.3rem solid #6d4c22;
    border-radius: 0.5rem;
    outline: 0.12rem solid var(--brass);
    background: #171310;
    box-shadow: 0 0.8rem 2rem #0009;
    color: #f7e3b0;
  }

  .board h1 {
    margin-bottom: 0.3rem;
    color: var(--brass);
    font-size: 1.2rem;
    text-align: center;
  }

  .wish {
    font-family: var(--display);
    font-size: 2.1rem;
    line-height: 1.15;
    text-align: center;
  }

  .board ol {
    margin: 0;
    padding: 0;
    list-style: none;
    font-size: calc(var(--row) * 0.56);
  }

  .board li {
    display: grid;
    grid-template-columns: 1.4em minmax(0, 1fr) auto;
    align-items: center;
    height: var(--row);
    padding: 0 0.5em 0 0.4em;
    border-top: 1px solid #4a3a26;
    border-left: 0.3em solid var(--team);
    line-height: 1;
  }

  .board .place {
    font-size: 0.65em;
    opacity: 0.75;
  }

  .board .team {
    overflow: hidden;
    padding-block: 0.15em; /* room for g and å inside the clipped box */
    font-weight: 700;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .board li strong {
    font-family: var(--display);
    font-weight: 400;
    font-size: 1.35em;
  }

  .board .first {
    background: var(--brass);
    color: var(--ink);
  }

  footer {
    position: absolute;
    inset: auto 1rem 0.7rem;
    display: flex;
    justify-content: center;
    gap: 0.7rem;
    font-size: 0.95rem;
  }

  .crowded footer {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    bottom: 0.45rem;
    gap: 0.4rem 0.6rem;
    font-size: 0.85rem;
  }

  .crowded .seat {
    max-width: none;
  }

  .seat {
    min-width: 0;
    max-width: 14rem;
  }

  .seat b {
    flex: none;
    margin-left: auto;
  }

  .locked {
    padding: 0 0.4em;
    border-radius: 0.2em;
    background: var(--ink);
    color: var(--paper);
    font-size: 0.8em;
  }

  .start {
    position: absolute;
    inset: 0;
    z-index: 2;
    display: grid;
    place-items: end center;
    width: 100%;
    padding-bottom: 5rem;
    border: 0;
    background: #0d211b55;
  }

  .start .btn {
    font-size: 1.5rem;
  }

  .sound {
    position: absolute;
    top: 0.5rem;
    right: 0.7rem;
    padding: 0.2rem 0.6rem;
    border: 0;
    border-radius: 0.3rem;
    background: #0d211b99;
    color: var(--paper);
    font-size: 0.7rem;
    opacity: 0.6;
  }

  .sound:is(:hover, :focus-visible) {
    opacity: 1;
  }

  .lost {
    position: absolute;
    top: 0.5rem;
    left: 0.7rem;
    padding: 0.2rem 0.8rem;
    border-radius: 0.3rem;
    background: var(--red);
    color: var(--paper);
    font-size: 0.9rem;
  }

  .rise {
    animation: rise 0.55s cubic-bezier(0.2, 0.8, 0.3, 1);
  }

  @keyframes rise {
    from {
      opacity: 0;
      transform: translateY(1.5rem);
    }
  }

  @keyframes slam {
    from {
      opacity: 0;
      scale: 1.5;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .rise,
    .stop {
      animation: none;
    }
  }
</style>
