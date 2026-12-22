import { expect, test } from 'vitest';
import { isJourney, move, newId, newQuestion, newRound, removeQuestion, songs } from './rounds';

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

test('the song stays when its first question is removed', () => {
  const ask = (text: string, extra = {}) => ({ ...newQuestion(), text, ...extra });
  const list = [
    ask('Titel?', { cue: 'Spela introt', seconds: 0 }),
    ask('Artist?', { same_song: true }),
    ask('Ny låt?', { cue: 'Annan' }),
  ];
  const texts = () => songs(list).map((song) => song.map((question) => question.text));
  expect(texts()).toEqual([['Titel?', 'Artist?'], ['Ny låt?']]);
  removeQuestion(list, 0);
  expect(texts()).toEqual([['Artist?'], ['Ny låt?']]);
  expect(list[0]).toMatchObject({ cue: 'Spela introt', seconds: 0, same_song: false });
  removeQuestion(list, 0);
  expect(list).toMatchObject([{ text: 'Ny låt?', cue: 'Annan' }]);
});
