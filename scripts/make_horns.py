"""Synthesise the horns teams can choose between.

Only needed after changing them: uv run --no-project --with numpy python scripts/make_horns.py
"""

import wave
from pathlib import Path

import numpy as np

OUT = Path(__file__).parents[1] / "frontend/src/tv/horns"
RATE = 44100
rng = np.random.default_rng(4)


def clock(length):
    return np.arange(int(length * RATE)) / RATE


def phase(frequency):
    return 2 * np.pi * np.cumsum(frequency) / RATE


def envelope(n, attack, release):
    t = np.arange(n) / RATE
    return (
        np.clip(t / attack, 0, 1) ** 0.7
        * np.clip((n / RATE - t) / release, 0, 1) ** 1.3
    )


def band(x, low, high):
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    gain = 1 / (1 + (low / np.maximum(f, 1)) ** 4) / (1 + (f / high) ** 4)
    return np.fft.irfft(np.fft.rfft(x) * gain, len(x))


def air(n, low, high):
    return band(rng.normal(size=n), low, high)


def reed(pitch, length, bright=1.1, attack=0.06, release=0.25):
    """One horn bell: rich overtones, a pitch that settles, and some air."""
    t = clock(length)
    out = np.zeros(len(t))
    for detune in (-0.0022, 0.0022):
        f = pitch * (1 + detune) * (1 - 0.035 * np.exp(-t / 0.05))
        f = f * (1 + 0.0015 * np.sin(2 * np.pi * 5.3 * t))
        f = f * (1 - 0.03 * np.clip((t - (length - release)) / release, 0, 1))
        p = phase(f)
        for k in range(1, 26):
            if pitch * k < 9000:
                onset = 1 - np.exp(-t / (0.012 * k**0.6))
                out += np.sin(k * p + k * k * 0.7) / k**bright * onset
    out += air(len(t), pitch * 2, 5000) * 0.24
    return out * envelope(len(t), attack, release)


def chord(notes, length, **shape):
    return sum(reed(note, length, **shape) for note in notes)


def whistle(pitch, length):
    t = clock(length)
    p = phase(
        pitch * (1 - 0.09 * np.exp(-t / 0.09)) * (1 + 0.005 * np.sin(2 * np.pi * 6 * t))
    )
    tone = np.sin(p) + 0.28 * np.sin(2 * p) + 0.16 * np.sin(3 * p)
    return (tone + air(len(t), pitch, pitch * 4) * 0.5) * envelope(len(t), 0.1, 0.35)


def glide(curve, length, bright, attack, release, mouth=None, growl=0.0):
    """A horn that follows a curve of (time, pitch). `mouth` is (time, formant, formant)."""
    t = clock(length)
    f = np.interp(t, *zip(*curve, strict=True))
    p = phase(f)
    out = np.zeros(len(t))
    for k in range(1, 40):
        level = k**-bright * (f * k < 8000)
        if mouth:
            times, first, second = zip(*mouth, strict=True)
            near_first = np.exp(-(((f * k - np.interp(t, times, first)) / 170) ** 2))
            near_second = np.exp(-(((f * k - np.interp(t, times, second)) / 260) ** 2))
            level = level * (0.06 + near_first + 0.7 * near_second)
        out += level * np.sin(k * p + k * k * 0.5)
    out *= 1 + growl * np.sign(np.sin(2 * np.pi * 38 * t))
    out += air(len(t), 400, 4000) * 0.06 * np.abs(out).max()
    return out / np.abs(out).max() * envelope(len(t), attack, release)


def sequence(length, *parts):
    out = np.zeros(int(length * RATE))
    for start, sound in parts:
        first = int(start * RATE)
        sound = sound[: len(out) - first]
        out[first : first + len(sound)] += sound
    return out


def trombone():
    parts, start = [], 0.0
    for pitch, length in ((294, 0.34), (277, 0.34), (262, 0.34), (247, 1.3)):
        last = length > 1
        times = np.linspace(0, length, 60)
        sag = 1 - 0.1 * (times / length) ** 2 * last
        wobble = 1 + 0.022 * last * np.sin(2 * np.pi * 5.5 * times)
        opening = np.abs(np.sin(np.pi * (times * 3 if last else times / length)))
        curve = list(zip(times, pitch * sag * wobble, strict=True))
        mouth = [(t, 420 + 380 * o, 1200) for t, o in zip(times, opening, strict=True)]
        parts.append(
            (start, glide(curve, length, 0.8, 0.04, 0.4 if last else 0.1, mouth))
        )
        start += length + 0.04
    return sequence(start + 0.1, *parts)


def save(name, sound, drive=1.4):
    """Add some echo, as if outdoors, and even out the volume."""
    tail = clock(1.4)
    room = air(len(tail), 120, 2600) * np.exp(-tail / 0.33)
    room /= np.sqrt((room**2).sum())
    sound = sound / np.abs(sound).max()
    size = len(sound) + len(tail)
    echo = np.fft.irfft(np.fft.rfft(sound, size) * np.fft.rfft(room, size), size)
    sound = np.tanh(drive * (np.pad(sound, (0, len(tail))) + 0.3 * echo))
    sound = sound[: np.flatnonzero(np.abs(sound) > 0.004)[-1] + 1]
    sound[-2000:] *= np.linspace(1, 0, 2000)
    sound *= 0.85 / np.abs(sound).max()
    with wave.open(str(OUT / f"{name}.wav"), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((sound * 32767).astype("<i2").tobytes())
    print(f"{name:10} {len(sound) / RATE:.2f} s")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    save("deep", chord((98, 147), 2.2, bright=0.95, attack=0.12, release=0.5))
    blast = (277, 349, 415)
    save(
        "blasts",
        sequence(1.7, (0, chord(blast, 0.32, release=0.1)), (0.48, chord(blast, 1.1))),
    )
    save("whistle", sum(whistle(pitch, 1.9) for pitch in (392, 494, 587)))
    save(
        "ahooga",
        sequence(
            1.5,
            (
                0,
                0.8 * glide([(0, 190), (0.22, 290)], 0.24, 0.6, 0.02, 0.05, growl=0.35),
            ),
            (
                0.25,
                glide(
                    [(0, 300), (0.18, 560), (0.6, 540), (0.75, 330)],
                    *(0.78, 0.6, 0.02, 0.08),
                    growl=0.3,
                ),
            ),
            (
                1.04,
                0.9 * glide([(0, 300), (0.35, 150)], 0.38, 0.6, 0.02, 0.15, growl=0.4),
            ),
        ),
    )
    toot = [
        sum(whistle(pitch, length) for pitch in (1175, 1480)) for length in (0.28, 0.7)
    ]
    save("toy", sequence(1.2, (0, toot[0]), (0.4, toot[1])), drive=1.0)
    save("trombone", trombone())
