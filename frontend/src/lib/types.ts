export type RoundKind = 'city' | 'person' | 'questions' | 'music';
export type Phase =
  'lobby' | 'intro' | 'clue' | 'braked' | 'question' | 'judging' | 'reveal' | 'scores' | 'finished';

export type Horn = 'deep' | 'blasts' | 'whistle' | 'ahooga' | 'toy' | 'trombone';

export type Theme = 'standard' | 'new_year';

export interface TeamView {
  id: string;
  name: string;
  color: number;
  horn: Horn;
  score: number;
  connected: boolean;
  answered: boolean;
  locked_points: number | null;
}

export interface PublicView {
  phase: Phase;
  step: string;
  game_title: string;
  theme: Theme;
  teams: TeamView[];
  round: { number: number; total: number; kind: RoundKind; title: string } | null;
  clue: {
    number: number;
    total: number;
    points: number;
    seconds: number;
    text: string;
    image: string | null;
  } | null;
  question: {
    number: number;
    total: number;
    seconds: number;
    /** Several when they are about the same song. */
    parts: { points: number; text: string; image: string | null }[];
  } | null;
  braked: string | null;
  /** When the clue or question closes. Null without a time limit and while a team has braked. */
  deadline: number | null;
  /** One for each question asked now, and always one in a journey. */
  reveal: Reveal[] | null;
}

export interface Reveal {
  answer: string;
  fact: string;
  image: string | null;
  results: { team_id: string; text: string; correct: boolean; points: number }[];
}

export interface TvView extends PublicView {
  pin: string;
  join_url: string | null;
  audio: { run: number; src: string; start: number } | null;
}

export interface PlayView extends PublicView {
  you: string;
  /** In the same order as the questions, with blank ones as empty texts. */
  your_answers: string[] | null;
}

export interface HostView extends PublicView {
  pin: string;
  join_url: string | null;
  base_url: string | null;
  tv_count: number;
  audio_playing: boolean;
  phones: Record<string, boolean>;
  rounds: { kind: RoundKind; title: string; answer: string | null }[];
  adjustments: { team_id: string; points: number; reason: string }[];
  secret: {
    clues?: { points: number; text: string; image: string | null }[];
    audio?: string | null;
    spotify?: string | null;
    cue?: string;
    parts: SecretPart[];
  } | null;
}

export interface SecretPart {
  text: string;
  answer: string;
  accepted: string[];
  fact: string;
  attempts: {
    team_id: string;
    text: string;
    points: number;
    suggestion: boolean;
    correct: boolean;
  }[];
}

// --- game content, as in backend/src/sparet/models.py ---

export interface Clue {
  points: number;
  text: string;
  image: string | null;
}

export interface JourneyRound {
  id: string;
  kind: 'city' | 'person';
  title: string;
  answer: string;
  accepted: string[];
  clues: Clue[];
  /** For each clue. */
  seconds: number;
  fact: string;
  image: string | null;
}

export interface Question {
  id: string;
  text: string;
  answer: string;
  accepted: string[];
  points: number;
  seconds: number;
  image: string | null;
  fact: string;
  audio: string | null;
  audio_start: number;
  spotify: string | null;
  cue: string;
  /** One more question about the song before it. */
  same_song: boolean;
}

export interface QuizRound {
  id: string;
  kind: 'questions' | 'music';
  title: string;
  questions: Question[];
}

export type Round = JourneyRound | QuizRound;

export interface Game {
  schema_version: 1;
  id: string;
  title: string;
  theme: Theme;
  rounds: Round[];
}

export interface GameSummary {
  id: string;
  title: string;
  rounds: RoundKind[];
  problems: string[];
}
