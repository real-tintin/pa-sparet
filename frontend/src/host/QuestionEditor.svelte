<script lang="ts">
  import type { Question } from '../lib/types';
  import AnswerFields from './AnswerFields.svelte';
  import FilePicker from './FilePicker.svelte';

  let {
    question = $bindable(),
    music,
    first,
  }: { question: Question; music: boolean; first: boolean } = $props();
</script>

<label class="field">
  Fråga
  <textarea bind:value={question.text} rows="2" maxlength="1000"></textarea>
</label>
<AnswerFields bind:answer={question.answer} bind:accepted={question.accepted} />
<div class="numbers">
  <label class="field">
    Poäng
    <input type="number" bind:value={question.points} min="0" max="100" required />
  </label>
  <label class="field">
    Svarstid, sekunder
    <input type="number" bind:value={question.seconds} min="0" max="600" required />
    <small>0 = ingen tidsgräns</small>
  </label>
</div>
{#if music}
  <fieldset>
    <legend>Musik</legend>
    {#if !first}
      <label class="check">
        <input type="checkbox" bind:checked={question.same_song} />
        Samma låt som förra frågan
      </label>
    {/if}
    {#if first || !question.same_song}
      <label class="field">
        Spotify-länk till låten
        <input
          value={question.spotify ? `https://open.spotify.com/track/${question.spotify}` : ''}
          onchange={(event) => (question.spotify = event.currentTarget.value.trim() || null)}
          placeholder="https://open.spotify.com/track/…"
        />
        <small>Öppnas i Spotify från värdvyn. Du startar och pausar själv.</small>
      </label>
      <label class="field">
        Notis till spelledaren
        <input bind:value={question.cue} maxlength="1000" placeholder="Börja vid 0:45" />
      </label>
      <div class="field">
        Eller en egen ljudfil, som spelas på tv:n
        <FilePicker bind:value={question.audio} kind="audio" label="Ljudfil" />
      </div>
      {#if question.audio}
        <label class="field">
          Starta ljudfilen vid, sekunder
          <input
            type="number"
            bind:value={question.audio_start}
            min="0"
            max="3600"
            step="0.5"
            required
          />
        </label>
      {/if}
    {/if}
  </fieldset>
{/if}
<FilePicker bind:value={question.image} kind="image" label="Bild" />
<label class="field">
  Fakta som visas med svaret
  <textarea bind:value={question.fact} rows="2" maxlength="1000"></textarea>
</label>

<style>
  .numbers {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 11rem));
    gap: 0.8rem;
  }

  fieldset {
    display: grid;
    gap: 0.8rem;
    min-width: 0;
    margin: 0;
    border: 1px dashed var(--brass-dark);
    border-radius: 5px;
  }

  .check {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    min-height: 44px;
  }

  legend {
    font-weight: 700;
  }
</style>
