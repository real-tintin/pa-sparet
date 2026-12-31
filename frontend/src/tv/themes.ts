import type { Theme } from '../lib/types';

/** How the TV looks in each theme. Themes never change rules or points. */
export interface Look {
  sky: string;
  /** Fades in as the clues go by. */
  lateSky: string;
  stars: boolean;
  /** Snow on the roofs. */
  snow: boolean;
  /** Rockets at the end of a journey and of the game. */
  fireworks: boolean;
  /** Shown above the final scores. */
  wish: string;
  sun: string;
  far: string;
  middleTrees: string;
  middleLand: string;
  nearTrees: string;
  nearLand: string;
  windows: string;
  bank: string;
  ballast: string;
}

const standard: Look = {
  sky: 'linear-gradient(#87aeb3, #c9d2b8 45%, #f3dfae 65%)',
  lateSky: 'linear-gradient(#27394f, #8d5d5c 42%, #eaa45b 62%)',
  stars: false,
  snow: false,
  fireworks: false,
  wish: '',
  sun: '#fff0bd',
  far: '#93a99a',
  middleTrees: '#4a6e5b',
  middleLand: '#577a5f',
  nearTrees: '#1f4636',
  nearLand: '#6f8650',
  windows: '#f2e6c9',
  bank: '#4b3d2e',
  ballast: '#75634c',
};

export const LOOKS: Record<Theme, Look> = {
  standard,
  new_year: {
    sky: 'linear-gradient(#070d24, #17274f 42%, #44527f 65%)',
    lateSky: 'linear-gradient(#03060f, #0c1636 42%, #283260 65%)',
    stars: true,
    snow: true,
    fireworks: true,
    wish: 'Gott nytt år!',
    sun: '#f4f1e0',
    far: '#7787ad',
    middleTrees: '#2c4759',
    middleLand: '#a3b4cf',
    nearTrees: '#1b3741',
    nearLand: '#dce6f2',
    windows: '#ffd98a',
    bank: '#aebcd2',
    ballast: '#7d8798',
  },
};
