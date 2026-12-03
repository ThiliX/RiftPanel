"""Synthesise RiftPanel's original sound effects (no samples are used)."""

import math
import random
import struct
import wave
from pathlib import Path

RATE = 44_100
OUT = Path(__file__).resolve().parents[1] / "src/riftpanel/resources/sounds"


def noise(seconds, low, high, seed):
    """Noise with everything outside roughly low..high Hz softened away."""
    rng = random.Random(seed)
    a = 1 - math.exp(-2 * math.pi * high / RATE)
    b = 1 - math.exp(-2 * math.pi * low / RATE)
    fast = slow = 0.0
    out = []
    for _ in range(int(seconds * RATE)):
        fast += a * (rng.uniform(-1, 1) - fast)
        slow += b * (fast - slow)
        out.append(fast - slow)
    return out


def shape(samples, envelope):
    last = max(1, len(samples) - 1)
    return [v * envelope(i / last) for i, v in enumerate(samples)]


def mix(*layers):
    out = [0.0] * max(start + len(s) for start, s in layers)
    for start, samples in layers:
        for i, v in enumerate(samples):
            out[start + i] += v
    return out


def save(name, samples, peak=0.8):
    top = max(abs(v) for v in samples)
    fade = 400
    for i in range(fade):
        samples[-1 - i] *= i / fade
    data = b"".join(struct.pack("<h", int(v / top * peak * 32767)) for v in samples)
    OUT.mkdir(parents=True, exist_ok=True)
    with wave.open(str(OUT / name), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes(data)


def swish(seconds, seed, crackles):
    """Paper moving through air, with small random crinkles."""
    rng = random.Random(seed)
    body = shape(noise(seconds, 900, 6500, seed), lambda t: math.sin(math.pi * t**0.7) ** 2)
    layers = [(0, body)]
    for _ in range(crackles):
        at = int(min(0.9, abs(rng.gauss(0.4, 0.2))) * seconds * RATE)
        snap = shape(noise(0.012, 2500, 9000, rng.random()), lambda t: (1 - t) ** 3)
        layers.append((at, [v * rng.uniform(0.2, 0.8) for v in snap]))
    return mix(*layers)


def thump(seed, seconds=0.22):
    return shape(noise(seconds, 60, 320, seed), lambda t: math.exp(-7 * t))


def at(seconds):
    return int(seconds * RATE)


save("page_turn.wav", swish(0.48, 7, 16), 0.7)
save("book_open.wav", mix((0, [v * 2 for v in thump(3)]), (at(0.05), swish(0.6, 11, 10))), 0.6)
save("book_close.wav", mix((0, swish(0.28, 5, 6)), (at(0.22), [v * 7 for v in thump(9, 0.3)])), 0.75)
save("bookmark.wav", mix((0, swish(0.12, 13, 3)), (at(0.07), [v * 3 for v in thump(17, 0.1)])), 0.5)
print("sounds written to", OUT)
