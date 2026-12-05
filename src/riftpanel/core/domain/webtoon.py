"""Webtoons: comics drawn as one long vertical strip, read by scrolling instead of turning pages."""

from __future__ import annotations

import math
from collections.abc import Sequence
from statistics import median

from .enums import PageLayout
from .models import Page

TALL = 0.45  # width / height; printed comic pages are about 0.65, webtoon strips far narrower
SLICE = 4096  # the tallest piece of picture shown at once: graphics cards can't draw very tall images


def looks_like_webtoon(pages: Sequence[Page]) -> bool:
    return bool(pages) and median(p.aspect for p in pages) < TALL


def is_webtoon(layout: PageLayout | None, pages: Sequence[Page]) -> bool:
    if layout is not None:
        return layout is PageLayout.WEBTOON
    return looks_like_webtoon(pages)


def decoded_size(page: Page, width: int) -> tuple[int, int]:
    """The size a page is decoded at to fill ``width`` (never enlarged), as the image processor does."""
    w, h = (page.height, page.width) if page.rotation % 180 else (page.width, page.height)
    scale = min(1.0, width / w) if width > 0 else 1.0
    if scale < 1.0:
        return max(1, round(w * scale)), max(1, round(h * scale))
    return w, h


def slices(page: Page, width: int) -> list[float]:
    """The share of the page's height each slice covers, top to bottom."""
    _, height = decoded_size(page, width)
    count = max(1, math.ceil(height / SLICE))
    return [(min(height, (n + 1) * SLICE) - n * SLICE) / height for n in range(count)]


__all__ = ["SLICE", "decoded_size", "is_webtoon", "looks_like_webtoon", "slices"]
