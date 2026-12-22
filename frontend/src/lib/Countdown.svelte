<script lang="ts">
  import { onMount } from 'svelte';

  let { deadline, now, onzero }: { deadline: number; now: () => number; onzero?: () => void } =
    $props();

  let left = $state(Infinity);
  let fired = false;

  onMount(() => {
    const tick = () => {
      left = Math.max(0, deadline - now());
      if (left === 0 && !fired) {
        fired = true;
        onzero?.();
      }
    };
    tick();
    const timer = setInterval(tick, 100);
    return () => clearInterval(timer);
  });
</script>

<span class="countdown" class:urgent={left <= 5} role="timer">
  {Number.isFinite(left) ? Math.ceil(left) : ''}
</span>

<style>
  .countdown {
    display: inline-grid;
    place-items: center;
    width: 2.4em;
    height: 2.4em;
    border: 0.14em solid var(--brass);
    border-radius: 50%;
    background: var(--paper);
    color: var(--ink);
    font-family: var(--display);
    line-height: 1;
    font-variant-numeric: tabular-nums;
  }

  .urgent {
    border-color: var(--red);
    color: var(--red);
  }
</style>
