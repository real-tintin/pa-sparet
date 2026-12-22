<script lang="ts">
  let { seconds = $bindable() }: { seconds: number } = $props();
</script>

<label class="field">
  Svarstid, sekunder
  <input type="number" bind:value={seconds} min="0" max="600" required />
  <small>0 = ingen tidsgräns</small>
</label>
