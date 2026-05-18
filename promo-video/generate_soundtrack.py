from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "promo-video" / "output"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SAMPLE_RATE = 44100
DURATION = 25
TOTAL = SAMPLE_RATE * DURATION


def env_decay(t: float, start: float, length: float) -> float:
    if t < start or t > start + length:
        return 0.0
    x = (t - start) / length
    return math.exp(-7 * x)


def kick(t: float, beat: float) -> float:
    e = env_decay(t, beat, 0.22)
    if e == 0:
        return 0.0
    freq = 42 + 55 * e
    return math.sin(2 * math.pi * freq * (t - beat)) * e


def hat(t: float, beat: float, rnd: random.Random) -> float:
    e = env_decay(t, beat, 0.055)
    if e == 0:
        return 0.0
    return (rnd.random() * 2 - 1) * e


def sweep(t: float, start: float, length: float, low: float, high: float) -> float:
    if t < start or t > start + length:
        return 0.0
    x = (t - start) / length
    freq = low + (high - low) * x
    amp = max(0.0, math.sin(math.pi * x)) ** 0.6
    return math.sin(2 * math.pi * freq * (t - start)) * amp


def glitch(t: float, start: float) -> float:
    if t < start or t > start + 0.22:
        return 0.0
    x = t - start
    gate = 1 if int(x * 95) % 2 == 0 else -1
    return math.sin(2 * math.pi * 1800 * x) * gate * (1 - x / 0.22)


def chime(t: float, start: float) -> float:
    e = env_decay(t, start, 1.1)
    if e == 0:
        return 0.0
    x = t - start
    return (math.sin(2 * math.pi * 880 * x) + 0.55 * math.sin(2 * math.pi * 1320 * x)) * e


def render() -> Path:
    rnd = random.Random(7)
    samples: list[int] = []
    beat_times = [5 + i * 0.5 for i in range(40)]
    hat_times = [5 + i * 0.25 for i in range(80)]

    for n in range(TOTAL):
        t = n / SAMPLE_RATE
        value = 0.0

        # Dark sub pulse once the product appears.
        for b in beat_times:
            value += 0.52 * kick(t, b)

        for h in hat_times:
            value += 0.075 * hat(t, h, rnd)

        # Scene transitions.
        value += 0.18 * sweep(t, 0.0, 4.8, 1200, 120)
        value += 0.42 * glitch(t, 4.78)
        value += 0.16 * sweep(t, 11.7, 0.45, 420, 2600)
        value += 0.12 * sweep(t, 17.75, 0.38, 1800, 260)
        value += 0.13 * sweep(t, 21.82, 0.32, 300, 2400)
        value += 0.34 * chime(t, 24.1)

        # Quiet synth bed.
        if t >= 5:
            value += 0.055 * math.sin(2 * math.pi * 55 * t)
            value += 0.035 * math.sin(2 * math.pi * 110 * t)

        value = max(-0.98, min(0.98, value))
        samples.append(int(value * 32767))

    out = OUT_DIR / "financial-pulse-soundtrack.wav"
    with wave.open(str(out), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(b"".join(struct.pack("<h", sample) for sample in samples))
    return out


if __name__ == "__main__":
    print(render())
