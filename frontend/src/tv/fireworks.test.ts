import { expect, test } from 'vitest';
import { Fireworks, type Bang, type Show } from './fireworks';

function watch(show: Show, seconds: number) {
  const heard: Bang[] = [];
  const fireworks = new Fireworks(show, 16 / 9, (what) => heard.push(what));
  let most = 0;
  for (let t = 0; t < seconds; t += 1 / 30) {
    fireworks.step(1 / 30);
    most = Math.max(most, fireworks.sparks.length);
  }
  return { fireworks, most, count: (what: Bang) => heard.filter((h) => h === what).length };
}

test('every rocket at the end of a trip bursts, and then it is over', () => {
  const { fireworks, count } = watch('trip', 12);
  expect(count('launch')).toBeGreaterThan(5);
  expect(count('burst')).toBe(count('launch'));
  expect(fireworks.done).toBe(true);
});

test('when nobody was right, one rocket fizzles out', () => {
  const { fireworks, count } = watch('fizzle', 6);
  expect([count('launch'), count('burst'), count('fizzle')]).toEqual([1, 0, 1]);
  expect(fireworks.done).toBe(true);
});

test('the finale goes on quietly, without piling up', () => {
  const { fireworks, count, most } = watch('finale', 300);
  expect(count('burst')).toBe(32);
  expect(fireworks.done).toBe(false);
  expect(most).toBeLessThan(2500);
  fireworks.stop();
  for (let i = 0; i < 100; i++) fireworks.step(1 / 30);
  expect(fireworks.done).toBe(true);
});
