import type { JourneyRound, Question, Round, RoundKind } from '../lib/types';

// crypto.randomUUID needs HTTPS, which a laptop on the home network doesn't have.
export function newId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
}

export const MAX_PARTS = 5; // as in backend/src/sparet/models.py

const POINTS = { city: [10, 8, 6, 4, 2], person: [5, 4, 3, 2, 1] };

export const isJourney = (round: Round): round is JourneyRound =>
  round.kind === 'city' || round.kind === 'person';

export const newQuestion = (): Question => ({
  id: newId(),
  text: '',
  answer: '',
  accepted: [],
  points: 2,
  seconds: 30,
  image: null,
  fact: '',
  audio: null,
  audio_start: 0,
  spotify: null,
  cue: '',
  same_song: false,
});

export function newRound(kind: RoundKind): Round {
  const base = { id: newId(), title: '' };
  if (kind === 'city' || kind === 'person') {
    const clues = POINTS[kind].map((points) => ({ points, text: '', image: null }));
    return { ...base, kind, answer: '', accepted: [], clues, seconds: 120, fact: '', image: null };
  }
  return { ...base, kind, questions: [newQuestion()] };
}

export function move<T>(list: T[], index: number, by: number): void {
  const [item] = list.splice(index, 1);
  list.splice(index + by, 0, item);
}

/** The questions of a music round, song by song. Those about one song are asked together. */
export function songs(questions: Question[]): Question[][] {
  const list: Question[][] = [];
  for (const question of questions) {
    if (list.length && question.same_song) list.at(-1)!.push(question);
    else list.push([question]);
  }
  return list;
}

/** Remove a question. If it held the music, the next one about the same song takes over. */
export function removeQuestion(questions: Question[], index: number): void {
  const [removed] = questions.splice(index, 1);
  const next = questions[index];
  if (removed.same_song || !next?.same_song) return;
  const { audio, audio_start, spotify, cue, seconds } = removed;
  Object.assign(next, { audio, audio_start, spotify, cue, seconds, same_song: false });
}
