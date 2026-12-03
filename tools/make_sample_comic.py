"""Draw a small original comic for trying RiftPanel during development.

Usage: python tools/make_sample_comic.py OUTPUT_FOLDER [PAGES]
"""

import random
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1400, 2150


def font(size):
    try:
        return ImageFont.truetype("bahnschrift.ttf", size)
    except OSError:
        return ImageFont.load_default(size)


def sky(size, top, bottom):
    column = Image.new("RGB", (1, size[1]))
    for y in range(size[1]):
        k = y / size[1]
        column.putpixel((0, y), tuple(int(a + (b - a) * k) for a, b in zip(top, bottom)))
    return column.resize(size)


def scene(rng, size):
    w, h = size
    image = sky(size, *[[rng.randint(20, 235) for _ in range(3)] for _ in range(2)])
    draw = ImageDraw.Draw(image)
    r = rng.randint(min(w, h) // 8, min(w, h) // 4)
    cx, cy = rng.randint(r, w - r), rng.randint(r, max(r + 1, h // 2))
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(250, 240, 210))
    for layer in range(3):
        base = h * (0.5 + 0.17 * layer)
        points = [(0, h)]
        for i in range(9):
            points.append((w * i / 8, base + rng.uniform(-h * 0.14, h * 0.06)))
        points.append((w, h))
        shade = 90 - layer * 32
        draw.polygon(points, fill=(shade, shade - 10, shade + 30))
    return image


def page(number, rng):
    image = Image.new("RGB", (W, H), "white")
    draw = ImageDraw.Draw(image)
    gap, edge, y = 26, 70, 70
    rows = rng.choice([(1, 2, 1), (2, 1, 2), (1, 1, 2), (2, 2)])
    height = (H - 2 * edge - 60 - gap * (len(rows) - 1)) // len(rows)
    for columns in rows:
        width = (W - 2 * edge - gap * (columns - 1)) // columns
        for column in range(columns):
            x = edge + column * (width + gap)
            image.paste(scene(rng, (width, height)), (x, y))
            draw.rectangle((x, y, x + width, y + height), outline="black", width=7)
            if rng.random() < 0.7:
                text = rng.choice(["Did you see that?", "Hold on!", "The rift is open.", "Not again...", "Run!"])
                box = (x + 40, y + 36, x + 60 + len(text) * 24, y + 126)
                draw.rounded_rectangle(box, 44, fill="white", outline="black", width=5)
                draw.text((x + 64, y + 56), text, font=font(42), fill="black")
        y += height + gap
    draw.text((W // 2, H - 60), str(number), font=font(40), fill="black", anchor="mm")
    return image


def cover():
    image = scene(random.Random(42), (W, H))
    draw = ImageDraw.Draw(image)
    draw.text((W // 2, 260), "SAMPLE COMIC", font=font(170), fill="white", anchor="mm",
              stroke_width=8, stroke_fill="black")
    draw.text((W // 2, H - 160), "Made for testing RiftPanel", font=font(60), fill="white", anchor="mm")
    return image


out = Path(sys.argv[1])
count = int(sys.argv[2]) if len(sys.argv) > 2 else 12
folder = out / "Sample Comic"
folder.mkdir(parents=True, exist_ok=True)
for n in range(1, count + 1):
    art = cover() if n == 1 else page(n, random.Random(n))
    art.save(folder / f"page{n}.jpg", quality=88)
with zipfile.ZipFile(out / "Sample Comic.cbz", "w") as archive:
    for file in folder.iterdir():
        archive.write(file, file.name)
print("wrote", folder)
