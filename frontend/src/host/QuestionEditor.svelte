<script lang="ts">
  import type { Question } from '../lib/types';
  import AnswerFields from './AnswerFields.svelte';
  import AnswerTime from './AnswerTime.svelte';
  import FilePicker from './FilePicker.svelte';

  // The time limit of a music question is set for the whole song.
  let { question = $bindable(), timed }: { question: Question; timed: boolean } = $props();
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
  {#if timed}<AnswerTime bind:seconds={question.seconds} />{/if}
</div>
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
</style>
