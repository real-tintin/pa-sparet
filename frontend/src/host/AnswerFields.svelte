<script lang="ts">
  let { answer = $bindable(), accepted = $bindable() }: { answer: string; accepted: string[] } =
    $props();
</script>

<div class="pair">
  <label class="field">
    Rätt svar
    <input bind:value={answer} maxlength="200" />
  </label>
  <label class="field">
    Godkänn också
    <input
      value={accepted.join(', ')}
      onchange={(event) =>
        (accepted = event.currentTarget.value
          .split(',')
          .map((part) => part.trim())
          .filter(Boolean)
          .slice(0, 30))}
    />
    <small>Andra namn, med komma emellan. Små stavfel godkänns ändå.</small>
  </label>
</div>

<style>
  .pair {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(15rem, 100%), 1fr));
    gap: 0.8rem;
  }
</style>
