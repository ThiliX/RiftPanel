"""Cut the book-opening, book-closing and bookmark sounds from their recordings.

Usage: python tools/cut_open_close.py flipping.wav one_page.wav   (mono, 16-bit)
The bookmark is a single page flick from an otherwise unused part of the flipping recording.
"""

import math
import sys
import wave
from array import array
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "src/riftpanel/resources/sounds"
RUMBLE = 90  # Hz; the recordings' low hum sits below this


def cut(source: str, name: str, start: float, end: float, peak: float, fade: float) -> None:
    with wave.open(source, "rb") as file:
        assert file.getnchannels() == 1 and file.getsampwidth() == 2
        rate = file.getframerate()
        samples = array("h", file.readframes(file.getnframes()))
    keep = math.exp(-2 * math.pi * RUMBLE / rate)
    part, last, out = [], 0, 0.0
    for value in samples[: int(end * rate)]:
        out = keep * (out + value - last)
        last = value
        part.append(out)
    part = part[int(start * rate) :]
    top = max(abs(v) for v in part)
    fade_in, fade_out = int(0.008 * rate), int(fade * rate)
    data = array("h", (
        int(v / top * peak * 32767 * min(1, i / fade_in, (len(part) - 1 - i) / fade_out))
        for i, v in enumerate(part)
    ))
    with wave.open(str(OUT / name), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(data.tobytes())


if __name__ == "__main__":
    cut(sys.argv[1], "book_open.wav", 9.85, 10.85, 0.6, 0.12)
    cut(sys.argv[2], "book_close.wav", 0.29, 0.69, 0.75, 0.15)
    cut(sys.argv[1], "bookmark.wav", 5.38, 5.64, 0.55, 0.08)
