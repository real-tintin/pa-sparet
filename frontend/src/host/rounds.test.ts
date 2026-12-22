import { expect, test } from 'vitest';
import { isJourney, move, newId, newRound } from './rounds';

test('a new journey starts with the points from the show', () => {
  const round = newRound('city');
  expect(isJourney(round) && round.clues.map((clue) => clue.points)).toEqual([10, 8, 6, 4, 2]);
});

test('ids are unique and accepted by the server', () => {
  const ids = new Set(Array.from({ length: 100 }, newId));
  expect(ids.size).toBe(100);
  for (const id of ids) expect(id).toMatch(/^[0-9a-f]{32}$/);
});

test('moving keeps every item', () => {
  const list = ['a', 'b', 'c'];
  move(list, 2, -1);
  expect(list).toEqual(['a', 'c', 'b']);
});
