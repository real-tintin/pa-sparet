import type { JourneyRound, Question, Round, RoundKind } from '../lib/types';

// crypto.randomUUID needs HTTPS, which a laptop on the home network doesn't have.
export function newId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
}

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
    return { ...base, kind, answer: '', accepted: [], clues, fact: '', image: null };
  }
  return { ...base, kind, questions: [newQuestion()] };
}

export function move<T>(list: T[], index: number, by: number): void {
  const [item] = list.splice(index, 1);
  list.splice(index + by, 0, item);
}
