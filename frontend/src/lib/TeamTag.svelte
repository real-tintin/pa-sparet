<script lang="ts">
  import type { Snippet } from 'svelte';
  import { TEAM_COLORS } from './labels';

  let {
    team,
    children,
    active = false,
  }: {
    team: { name: string; color: number; connected?: boolean };
    children?: Snippet;
    active?: boolean;
  } = $props();
</script>

<div
  class="tag"
  class:active
  class:offline={team.connected === false}
  style:--team={TEAM_COLORS[team.color]}
>
  <span class="name">{team.name}</span>
  {@render children?.()}
</div>

<style>
  /* A luggage tag: coloured edge with a punched hole. */
  .tag {
    display: flex;
    align-items: center;
    gap: 0.5em;
    min-width: 0;
    padding: 0.35em 0.7em 0.35em 1.7em;
    border-radius: 0.9em 0.25em 0.25em 0.9em;
    background:
      radial-gradient(circle at 0.75em 50%, #0d211b 0.2em, transparent 0.22em),
      linear-gradient(90deg, var(--team) 1.35em, var(--paper) 1.35em);
    color: var(--ink);
    font-weight: 700;
    box-shadow: 0 2px 6px #0005;
  }

  .name {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .active {
    outline: 0.18em solid var(--brass);
  }

  .offline .name {
    opacity: 0.45;
  }
</style>
