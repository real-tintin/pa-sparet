import '@fontsource/alfa-slab-one/latin.css';
import '@fontsource/zilla-slab/latin-400.css';
import '@fontsource/zilla-slab/latin-600.css';
import '@fontsource/zilla-slab/latin-700.css';
import './app.css';
import { mount } from 'svelte';

// Each screen is loaded on its own, so phones never download the editor or the train.
const screens = {
  '/tv': () => import('./tv/Tv.svelte'),
  '/host': () => import('./host/Host.svelte'),
  '/play': () => import('./play/Play.svelte'),
};

const path = location.pathname.replace(/\/+$/, '');
const load = screens[path as keyof typeof screens] ?? screens['/play'];
const { default: Screen } = await load();
mount(Screen, { target: document.getElementById('app')! });
