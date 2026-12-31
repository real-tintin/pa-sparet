/** Rockets for the TV. This is only the physics: Fireworks.svelte draws them. */

export type Show = 'trip' | 'fizzle' | 'finale';
export type Bang = 'launch' | 'burst' | 'crackle' | 'fizzle';

interface Launch {
  at: number;
  /** Small and silent, at the edge of the screen. */
  quiet?: boolean;
  /** Falls back without a bang. */
  dud?: boolean;
}

interface Rocket extends Launch {
  x: number;
  y: number;
  drift: number;
  rise: number;
  age: number;
}

export interface Spark {
  x: number;
  y: number;
  vx: number;
  vy: number;
  age: number;
  life: number;
  color: string;
  size: number;
}

const COLORS = ['#ffd36b', '#ff6b5e', '#7fd4ff', '#9df2a3', '#ff9be8', '#fff4d6'];
const GOLD = '#ffc65c';
const GROUND = 0.62; // the rockets come from behind the hills
const RISE_TIME = 1.1;

const TRIP = [0.4, 1.2, 1.8, 2.7, 3.3, 4.1, 4.9, 5.1, 5.3];
const FINALE = [
  ...Array.from({ length: 24 }, (_, i) => 0.4 + i * 0.65),
  ...Array.from({ length: 8 }, (_, i) => 16.6 + i * 0.16),
];

/** Lengths are in screen heights and times in seconds, so it looks the same on every TV. */
export class Fireworks {
  rockets: Rocket[] = [];
  sparks: Spark[] = [];
  private plan: Launch[];
  private time = 0;
  private side = 1;

  constructor(
    private show: Show,
    private width: number,
    private bang: (what: Bang) => void = () => {},
    private random = Math.random,
  ) {
    const times = { trip: TRIP, fizzle: [0.3], finale: FINALE }[show];
    this.plan = times.map((at) => ({ at, dud: show === 'fizzle' }));
  }

  get done() {
    return !this.plan.length && !this.rockets.length && !this.sparks.length;
  }

  /** No more rockets. The sparks in the air burn out. */
  stop() {
    this.plan = [];
    this.rockets = [];
    this.show = 'trip';
  }

  step(dt: number) {
    this.time += dt;
    while (this.plan.length && this.plan[0].at <= this.time) this.launch(this.plan.shift()!);
    // The last screen may stay up for a long time, so it never goes quite dark.
    if (this.show === 'finale' && !this.plan.length) {
      this.plan.push({ at: this.time + 1.8 + this.random() * 2, quiet: true });
    }

    for (const rocket of this.rockets) this.fly(rocket, dt);
    this.rockets = this.rockets.filter((rocket) => rocket.age < RISE_TIME);

    for (const spark of this.sparks) {
      spark.age += dt;
      const drag = Math.exp(-1.9 * dt);
      spark.vx *= drag;
      spark.vy = spark.vy * drag + 0.16 * dt;
      spark.x += spark.vx * dt;
      spark.y += spark.vy * dt;
    }
    this.sparks = this.sparks.filter((spark) => spark.age < spark.life);
  }

  private launch(launch: Launch) {
    // Mostly at the sides, where they don't hide the answer.
    this.side = -this.side;
    const reach = launch.quiet ? 0.08 : launch.dud ? 0.2 : 0.38;
    const x = (0.5 + this.side * (0.46 - this.random() * reach)) * this.width;
    const rise = launch.dud ? 0.26 : 0.26 + this.random() * 0.24;
    const drift = (this.random() - 0.5) * 0.12;
    this.rockets.push({ ...launch, x, y: GROUND, drift, rise, age: 0 });
    if (!launch.quiet) this.bang('launch');
  }

  private fly(rocket: Rocket, dt: number) {
    rocket.age += dt;
    const left = Math.max(0, 1 - rocket.age / RISE_TIME);
    rocket.y = GROUND - rocket.rise * (1 - left * left);
    rocket.x += rocket.drift * dt;
    this.spark(rocket, 0.03, 0.35, GOLD, 0.7);
    if (rocket.age < RISE_TIME) return;
    if (rocket.dud) {
      for (let i = 0; i < 14; i++) this.spark(rocket, 0.09, 1.3, GOLD, 0.8);
      this.bang('fizzle');
    } else {
      this.burst(rocket);
    }
  }

  private burst(rocket: Rocket) {
    const kind = this.random();
    const color = COLORS[Math.floor(this.random() * COLORS.length)];
    const second = COLORS[Math.floor(this.random() * COLORS.length)];
    const size = (rocket.quiet ? 0.2 : 0.42) + this.random() * 0.14;
    const count = rocket.quiet ? 36 : 96;
    for (let i = 0; i < count; i++) {
      const angle = (i / count) * Math.PI * 2;
      const ring = kind < 0.25;
      // A square root spreads the sparks evenly over the disc.
      const speed = size * (ring ? 0.95 + this.random() * 0.1 : Math.sqrt(this.random()));
      const willow = kind > 0.75;
      this.sparks.push({
        x: rocket.x,
        y: rocket.y,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed,
        age: 0,
        life: (willow ? 1.9 : 1.1) + this.random() * 0.6,
        color: willow ? GOLD : i % 3 ? color : second,
        size: 1,
      });
    }
    if (rocket.quiet) return;
    this.bang('burst');
    if (kind > 0.5) this.bang('crackle');
  }

  private spark({ x, y }: Rocket, spread: number, life: number, color: string, size: number) {
    this.sparks.push({
      x,
      y,
      vx: (this.random() - 0.5) * spread,
      vy: this.random() * spread,
      age: 0,
      life: life * (0.5 + this.random() * 0.5),
      color,
      size,
    });
  }
}
