"""A short comic drawn on the spot, for trying settings."""

from __future__ import annotations

import io
import random

from PIL import Image, ImageDraw, ImageFont

from ...domain.enums import SourceType
from ...domain.exceptions import SourceUnavailableError
from ...domain.models import Comic, ComicDetails, Page, SkippedFile, SourceEntry

WIDTH, HEIGHT, COUNT = 600, 900, 8
_INKS = ["#1f6f9e", "#5b49e0", "#b02f80", "#b88a22", "#0f6e56", "#a32d2d", "#2459cf", "#7a3a86"]
_ROWS = [(1, 2), (2, 1), (1, 1, 2), (2, 2), (1, 2, 1), (2, 1, 1)]


def _font(size: int):
    try:
        return ImageFont.truetype("bahnschrift.ttf", size)
    except OSError:
        return ImageFont.load_default(size)


def _scene(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], rng: random.Random) -> None:
    left, top, right, bottom = box
    width, height = right - left, bottom - top
    draw.rectangle(box, fill=rng.choice(_INKS))
    r = min(width, height) // 5
    x, y = rng.randint(left + r, right - r), top + r + height // 10
    draw.ellipse((x - r, y - r, x + r, y + r), fill="#fff3cf")
    for depth, shade in enumerate(("#3a2f72", "#241d4e", "#120f2c")):
        base = top + height * (0.55 + 0.15 * depth)
        points = [(left, bottom)]
        points += [(left + width * i // 5, int(base + rng.uniform(-0.1, 0.08) * height)) for i in range(6)]
        draw.polygon([*points, (right, bottom)], fill=shade)
    draw.rectangle(box, outline="#14122b", width=5)


def draw_page(number: int) -> Image.Image:
    rng = random.Random(number)
    image = Image.new("RGB", (WIDTH, HEIGHT), "#f7f3ea")
    draw = ImageDraw.Draw(image)
    if number == 1:
        _scene(draw, (0, 0, WIDTH, HEIGHT), rng)
        draw.text((WIDTH // 2, 130), "RIFTPANEL", font=_font(92), fill="white", anchor="mm",
                  stroke_width=5, stroke_fill="#14122b")
        return image
    rows = _ROWS[number % len(_ROWS)]
    tall = (HEIGHT - 110 - 14 * (len(rows) - 1)) // len(rows)
    y = 36
    for columns in rows:
        wide = (WIDTH - 72 - 14 * (columns - 1)) // columns
        for column in range(columns):
            x = 36 + column * (wide + 14)
            _scene(draw, (x, y, x + wide, y + tall), rng)
        y += tall + 14
    draw.text((WIDTH // 2, HEIGHT - 34), str(number), font=_font(26), fill="#14122b", anchor="mm")
    return image


class DemoPageSource:
    source_type = SourceType.FOLDER
    location = "demo"
    title = "Preview"

    def list_entries(self) -> tuple[list[SourceEntry], list[SkippedFile]]:
        return [SourceEntry(str(n), 1) for n in range(1, COUNT + 1)], []

    def read(self, locator: str) -> bytes:
        if not locator.isdigit() or not 1 <= int(locator) <= COUNT:
            raise SourceUnavailableError("There is no such page.")
        buffer = io.BytesIO()
        draw_page(int(locator)).save(buffer, "JPEG", quality=90)
        return buffer.getvalue()

    def read_info(self) -> bytes | None:
        return None

    def close(self) -> None:
        """Nothing is held open."""


def demo_comic() -> Comic:
    pages = tuple(Page(str(n), WIDTH, HEIGHT, 1, auto_order=n - 1) for n in range(1, COUNT + 1))
    return Comic(ComicDetails("Preview"), SourceType.FOLDER, "demo", pages)
