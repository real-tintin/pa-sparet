import ahooga from './horns/ahooga.wav';
import blasts from './horns/blasts.wav';
import deep from './horns/deep.wav';
import toy from './horns/toy.wav';
import trombone from './horns/trombone.wav';
import whistle from './horns/whistle.wav';
import type { Horn } from '../lib/types';
import type { Bang } from './fireworks';

const HORN_FILES: Record<Horn, string> = { deep, blasts, whistle, ahooga, toy, trombone };

/** Every sound is synthesised, here or by scripts/make_horns.py, so nothing needs a licence. */
export class Sound {
  muted = false;
  private context: AudioContext | null = null;
  private master: GainNode | null = null;
  private noise: AudioBuffer | null = null;
  private horns: Partial<Record<Horn, AudioBuffer>> = {};
  private playing: AudioBufferSourceNode | null = null;

  /** Browsers only allow sound after a click. */
  async enable() {
    if (!this.context) {
      this.context = new AudioContext();
      this.master = this.context.createGain();
      this.master.gain.value = 0.5;
      this.master.connect(this.context.destination);
      const rate = this.context.sampleRate;
      this.noise = this.context.createBuffer(1, rate * 2, rate);
      const data = this.noise.getChannelData(0);
      for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1;
      for (const name of Object.keys(HORN_FILES) as Horn[]) void this.load(name);
    }
    await this.context.resume();
  }

  private async load(name: Horn) {
    try {
      const file = await fetch(HORN_FILES[name]);
      this.horns[name] = await this.context!.decodeAudioData(await file.arrayBuffer());
    } catch (error) {
      console.warn(`Could not load the horn "${name}"`, error);
    }
  }

  private get ready() {
    return this.context?.state === 'running' && !this.muted;
  }

  private envelope(peak: number, attack: number, length: number, delay = 0) {
    const gain = this.context!.createGain();
    const at = this.context!.currentTime + delay;
    gain.gain.setValueAtTime(0.0001, at);
    gain.gain.exponentialRampToValueAtTime(peak, at + attack);
    gain.gain.exponentialRampToValueAtTime(0.0001, at + length);
    gain.connect(this.master!);
    return { gain, at };
  }

  private hiss(
    peak: number,
    attack: number,
    length: number,
    from: number,
    to: number,
    q = 1,
    delay = 0,
  ) {
    const { gain, at } = this.envelope(peak, attack, length, delay);
    const source = this.context!.createBufferSource();
    source.buffer = this.noise;
    source.loop = true;
    const filter = this.context!.createBiquadFilter();
    filter.type = 'bandpass';
    filter.Q.value = q;
    filter.frequency.setValueAtTime(from, at);
    filter.frequency.exponentialRampToValueAtTime(to, at + length);
    source.connect(filter).connect(gain);
    source.start(at, Math.random());
    source.stop(at + length);
  }

  private tone(
    frequency: number,
    peak: number,
    attack: number,
    length: number,
    delay = 0,
    type: OscillatorType = 'sine',
    bendTo = frequency,
  ) {
    const { gain, at } = this.envelope(peak, attack, length, delay);
    const oscillator = this.context!.createOscillator();
    oscillator.type = type;
    oscillator.frequency.setValueAtTime(frequency, at);
    oscillator.frequency.exponentialRampToValueAtTime(bendTo, at + length);
    oscillator.connect(gain);
    oscillator.start(at);
    oscillator.stop(at + length);
  }

  chuff(strong: boolean) {
    if (this.ready) this.hiss(strong ? 0.11 : 0.06, 0.02, 0.2, 700, 260);
  }

  whistle() {
    if (!this.ready) return;
    for (const [delay, length] of [
      [0, 0.5],
      [0.6, 1.3],
    ]) {
      for (const f of [587, 740, 880])
        this.tone(f, 0.07, 0.07, length, delay, 'triangle', f * 0.97);
    }
    this.hiss(0.08, 0.1, 1.9, 2600, 2200);
  }

  /** A team's horn. A new one cuts off the last, so a lively lobby doesn't become a racket. */
  horn(name: Horn) {
    const buffer = this.horns[name];
    if (!this.ready || !buffer) return;
    this.playing?.stop();
    const source = this.context!.createBufferSource();
    source.buffer = buffer;
    source.connect(this.master!);
    source.start();
    this.playing = source;
  }

  bell() {
    if (!this.ready) return;
    for (const [partial, peak] of [
      [1, 0.2],
      [2.76, 0.1],
      [5.4, 0.05],
    ]) {
      this.tone(784 * partial, peak, 0.005, 1.6 / partial + 0.3);
    }
  }

  rocket(what: Bang) {
    if (!this.ready) return;
    switch (what) {
      case 'launch':
        return this.hiss(0.09, 0.15, 1, 500, 2600, 4);
      case 'burst':
        this.tone(115, 0.4, 0.004, 0.7, 0, 'sine', 38);
        return this.hiss(0.3, 0.004, 0.9, 1100, 130, 0.6);
      case 'crackle':
        for (let i = 0; i < 16; i++) {
          this.hiss(0.12, 0.002, 0.03, 4200, 3000, 1, 0.45 + Math.random() * 0.9);
        }
        return;
      case 'fizzle':
        // Sputters out while it falls.
        for (let i = 0; i < 7; i++) {
          this.hiss(0.16 - i * 0.02, 0.01, 0.1, 1500 - i * 170, 500, 2, i * (0.1 + i * 0.025));
        }
    }
  }

  fanfare() {
    if (!this.ready) return;
    [392, 523, 659, 784].forEach((f, i) => {
      this.tone(f, 0.13, 0.02, i === 3 ? 1.2 : 0.3, i * 0.15, 'triangle');
      this.tone(f / 2, 0.08, 0.02, i === 3 ? 1.2 : 0.3, i * 0.15, 'triangle');
    });
  }
}
