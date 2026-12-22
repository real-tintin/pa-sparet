<script lang="ts">
  import type { Question } from '../lib/types';
  import AnswerTime from './AnswerTime.svelte';
  import FilePicker from './FilePicker.svelte';

  // The first question about a song holds the music and the time limit for all of them.
  let { question = $bindable() }: { question: Question } = $props();
</script>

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
    <input type="number" bind:value={question.audio_start} min="0" max="3600" step="0.5" required />
  </label>
{/if}
<AnswerTime bind:seconds={question.seconds} />
