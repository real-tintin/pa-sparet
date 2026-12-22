<script lang="ts">
  import { message, upload } from '../lib/api';

  let {
    value = $bindable(),
    kind,
    label,
  }: { value: string | null; kind: 'image' | 'audio'; label: string } = $props();

  let busy = $state(false);
  let error = $state('');

  async function pick(input: HTMLInputElement) {
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    busy = true;
    error = '';
    try {
      const { name } = await upload<{ name: string }>('/media', file);
      const isAudio = /\.(mp3|m4a|ogg|wav)$/.test(name);
      if (isAudio !== (kind === 'audio')) {
        throw new Error(kind === 'audio' ? 'Välj en ljudfil.' : 'Välj en bild.');
      }
      value = name;
    } catch (e) {
      error = message(e);
    } finally {
      busy = false;
    }
  }
</script>

<div class="picker">
  {#if value && kind === 'image'}<img src="/media/{value}" alt={label} />{/if}
  {#if value && kind === 'audio'}<audio src="/media/{value}" controls preload="metadata"
    ></audio>{/if}
  <label class="btn small">
    {busy
      ? 'Laddar upp …'
      : value
        ? `Byt ${label.toLowerCase()}`
        : `Lägg till ${label.toLowerCase()}`}
    <input
      class="visually-hidden"
      type="file"
      accept={kind === 'image'
        ? 'image/jpeg,image/png,image/webp,image/gif'
        : '.mp3,.m4a,.ogg,.wav,audio/*'}
      disabled={busy}
      onchange={(event) => pick(event.currentTarget)}
    />
  </label>
  {#if value}
    <button type="button" class="btn small danger" onclick={() => (value = null)}>
      Ta bort {label.toLowerCase()}
    </button>
  {/if}
  {#if error}<p class="error" role="alert">{error}</p>{/if}
</div>

<style>
  .picker {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
  }

  img {
    max-width: 9rem;
    max-height: 6rem;
    border-radius: 3px;
  }

  audio {
    max-width: 100%;
    height: 40px;
  }

  label:focus-within {
    outline: 3px solid var(--brass);
  }
</style>
