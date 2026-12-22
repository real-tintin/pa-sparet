"""Play three melodies, all long out of copyright, on a synthetic music box."""

import hashlib
import math
import struct
import wave
from pathlib import Path

OUT = Path(__file__).parents[2] / "backend/src/sparet/sample/media"
RATE = 22050
NOTES = {
    "C": 0,
    "C#": 1,
    "D": 2,
    "D#": 3,
    "E": 4,
    "F": 5,
    "F#": 6,
    "G": 7,
    "A": 9,
    "B": 11,
}

# (tempo in beats per minute, "note+octave:beats", with - for a rest)
MELODIES = {
    "ode": (
        132,
        (
            "E4:1 E4:1 F4:1 G4:1 G4:1 F4:1 E4:1 D4:1 C4:1 C4:1 D4:1 E4:1 E4:1.5 D4:.5 D4:2 "
            "E4:1 E4:1 F4:1 G4:1 G4:1 F4:1 E4:1 D4:1 C4:1 C4:1 D4:1 E4:1 D4:1.5 C4:.5 C4:2"
        ),
    ),
    "serenade": (
        138,
        (
            "G4:1 -:.5 D4:.5 G4:1 -:.5 D4:.5 G4:.5 D4:.5 G4:.5 B4:.5 D5:1 -:1 "
            "C5:1 -:.5 A4:.5 C5:1 -:.5 A4:.5 C5:.5 A4:.5 F#4:.5 A4:.5 D4:1 -:1"
        ),
    ),
    "mountain": (
        150,
        (
            "B3:.5 C#4:.5 D4:.5 E4:.5 F#4:.5 D4:.5 F#4:1 F4:.5 C#4:.5 F4:1 E4:.5 C4:.5 E4:1 "
            "B3:.5 C#4:.5 D4:.5 E4:.5 F#4:.5 D4:.5 F#4:.5 B4:.5 A4:.5 F#4:.5 D4:.5 F#4:.5 A4:2"
        ),
    ),
}


def render(tempo: int, score: str) -> bytes:
    notes = [part.split(":") for part in score.split()]
    beat = 60 / tempo
    samples = [0.0] * int((sum(float(b) for _, b in notes) * beat + 1.5) * RATE)
    start = 0.0
    for name, beats in notes:
        if name != "-":
            pitch = NOTES[name[:-1]] + 12 * int(name[-1]) + 12
            frequency = 440 * 2 ** ((pitch - 69) / 12)
            first = int(start * RATE)
            for i in range(min(int(1.4 * RATE), len(samples) - first)):
                t = i / RATE
                wave_ = sum(
                    math.sin(2 * math.pi * frequency * n * t)
                    * level
                    * math.exp(-t * decay)
                    for n, level, decay in (
                        (1, 0.6, 3),
                        (2, 0.25, 5),
                        (3, 0.18, 7),
                        (6, 0.06, 14),
                    )
                )
                samples[first + i] += wave_ * min(1, i / 60)
        start += float(beats) * beat
    peak = max(map(abs, samples))
    return struct.pack(f"<{len(samples)}h", *(int(s / peak * 26000) for s in samples))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (tempo, score) in MELODIES.items():
        path = OUT / f"{hashlib.md5(name.encode()).hexdigest()}.wav"
        with wave.open(str(path), "wb") as file:
            file.setnchannels(1)
            file.setsampwidth(2)
            file.setframerate(RATE)
            file.writeframes(render(tempo, score))
        print(name, path.name, path.stat().st_size // 1024, "kB")
