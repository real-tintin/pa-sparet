<script lang="ts">
  let { seconds = $bindable(), label = 'Svarstid' }: { seconds: number; label?: string } = $props();
</script>

<label class="field">
  {label}, sekunder
  <input type="number" bind:value={seconds} min="0" max="600" required />
  <small>0 = ingen tidsgräns</small>
</label>
