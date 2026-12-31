import type { Horn, RoundKind, TeamView, Theme } from './types';

export const KIND: Record<RoundKind, { name: string; headline: string }> = {
  city: { name: 'Resa', headline: 'Vart är vi på väg?' },
  person: { name: 'Vem där?', headline: 'Vem där?' },
  questions: { name: 'Frågor', headline: 'Frågor' },
  music: { name: 'Musik', headline: 'Musikfrågor' },
};

export const HORNS: Record<Horn, string> = {
  deep: 'Djupa tutan',
  blasts: 'Två signaler',
  whistle: 'Ångvisslan',
  ahooga: 'Ahooga',
  toy: 'Leksakståget',
  trombone: 'Sorgsna trombonen',
};

export const THEMES: Record<Theme, string> = {
  standard: 'Standard',
  new_year: 'Nyår',
};

/** Ten colours that can be told apart across a room. Names help when colours don't. */
export const TEAM_COLORS = [
  '#b3321f',
  '#1f5f99',
  '#d9971e',
  '#2f7d4f',
  '#7a3f8f',
  '#cf6a2b',
  '#26808a',
  '#a83a66',
  '#6b5a2a',
  '#4a5568',
];

export const roundTitle = (round: { kind: RoundKind; title: string }) =>
  round.title || KIND[round.kind].headline;

/** Highest score first. Teams with equal scores share a place. */
export function ranking(teams: TeamView[]): (TeamView & { place: number })[] {
  return [...teams]
    .sort((a, b) => b.score - a.score || a.name.localeCompare(b.name, 'sv'))
    .map((team, _, all) => ({
      ...team,
      place: 1 + all.filter((other) => other.score > team.score).length,
    }));
}
