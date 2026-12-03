"""Cut the page-turn recording into the app's sound effects.

Usage: python tools/cut_page_turns.py recording.wav   (mono, 16-bit)
"""

import sys
import wave
from array import array
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "src/riftpanel/resources/sounds"
# Start and end of each turn, in seconds.
TURNS = [(0.22, 0.72), (1.68, 2.86), (3.72, 4.60), (5.86, 6.72), (7.98, 8.72)]
PEAK = 0.7


def main() -> None:
    with wave.open(sys.argv[1], "rb") as file:
        assert file.getnchannels() == 1 and file.getsampwidth() == 2
        rate = file.getframerate()
        samples = array("h", file.readframes(file.getnframes()))
    for number, (start, end) in enumerate(TURNS, start=1):
        part = samples[int(start * rate) : int(end * rate)]
        top = max(abs(v) for v in part)
        fade_in, fade_out = int(0.01 * rate), int(0.08 * rate)
        for i, value in enumerate(part):
            gain = min(1, i / fade_in, (len(part) - 1 - i) / fade_out)
            part[i] = int(value / top * PEAK * 32767 * gain)
        with wave.open(str(OUT / f"page_turn_{number}.wav"), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(rate)
            out.writeframes(part.tobytes())


if __name__ == "__main__":
    main()
