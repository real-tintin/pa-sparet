import { svelte } from '@sveltejs/vite-plugin-svelte';
import { defineConfig } from 'vitest/config';

const backend = 'http://127.0.0.1:8001';

export default defineConfig({
  plugins: [svelte()],
  server: {
    host: '127.0.0.1',
    port: 5183,
    strictPort: true,
    proxy: { '/api': backend, '/media': backend, '/ws': { target: backend, ws: true } },
  },
  test: { include: ['src/**/*.test.ts'] },
});
