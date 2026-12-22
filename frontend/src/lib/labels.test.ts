import { expect, test } from 'vitest';
import { ranking, TEAM_COLORS } from './labels';
import type { TeamView } from './types';

const team = (name: string, score: number) => ({ id: name, name, score }) as TeamView;

test('equal scores share a place and the next place is skipped', () => {
  const places = ranking([team('C', 4), team('B', 9), team('A', 9)]).map((t) => [t.name, t.place]);
  expect(places).toEqual([
    ['A', 1],
    ['B', 1],
    ['C', 3],
  ]);
});

test('every team gets its own colour', () => {
  expect(new Set(TEAM_COLORS).size).toBe(10);
});
