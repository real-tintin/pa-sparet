import js from '@eslint/js';
import prettier from 'eslint-config-prettier';
import svelte from 'eslint-plugin-svelte';
import globals from 'globals';
import ts from 'typescript-eslint';
import svelteConfig from './frontend/svelte.config.js';

export default ts.config(
  { ignores: ['**/dist/', '**/test-results/', '**/playwright-report/', 'backend/', '.data/'] },
  js.configs.recommended,
  ts.configs.recommended,
  svelte.configs.recommended,
  prettier,
  svelte.configs.prettier,
  { languageOptions: { globals: { ...globals.browser, ...globals.node } } },
  {
    files: ['**/*.svelte', '**/*.svelte.ts'],
    languageOptions: { parserOptions: { parser: ts.parser, svelteConfig } },
  },
  {
    rules: {
      // TypeScript already checks this, and knows more names.
      'no-undef': 'off',
      // It can't see bind:this, and TypeScript checks this too.
      'no-unassigned-vars': 'off',
      // That rule is about SvelteKit's router, which isn't used here.
      'svelte/no-navigation-without-resolve': 'off',
    },
  },
);
