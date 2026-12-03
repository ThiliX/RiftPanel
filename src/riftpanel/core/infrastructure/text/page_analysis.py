"""Reads each page once (its text and a fingerprint of the picture) and remembers it."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
from collections.abc import Callable, Sequence
from pathlib import Path

from PIL import Image, ImageStat

from ...application.ports.page_source import PageSource
from ...domain.exceptions import RiftPanelError
from ...domain.extras import PageFacts
from ...domain.models import Comic, Page
from ..cache.credits_store import credits_key
from ..imaging.processor import DecodedImage, PillowImageProcessor
from . import page_text

log = logging.getLogger(__name__)
_VERSION = 1
_BATCH = 16


def fingerprint(picture: DecodedImage) -> int:
    """Nearly equal for the same picture saved differently. 0 for plain pages."""
    image = Image.frombytes("RGBA", (picture.width, picture.height), picture.rgba).convert("L")
    if ImageStat.Stat(image).stddev[0] < 12:
        return 0
    grey = image.resize((17, 16), Image.Resampling.BOX).tobytes()
    value = 0
    for row in range(16):
        for x in range(row * 17, row * 17 + 16):
            value = value * 2 + (grey[x] > grey[x + 1])
    return value


class PageAnalyzer:
    def __init__(self, directory: Path, processor: PillowImageProcessor) -> None:
        self._directory = directory
        self._processor = processor
        self._lock = threading.Lock()

    def _path(self, comic: Comic) -> Path:
        return self._directory / (hashlib.sha256(credits_key(comic).encode()).hexdigest()[:32] + ".json")

    def known(self, comic: Comic) -> dict[str, PageFacts]:
        try:
            data = json.loads(self._path(comic).read_text("utf-8"))
            if data["version"] != _VERSION:
                return {}
            return {k: PageFacts(tuple(map(str, v[0])), int(v[1], 16)) for k, v in data["pages"].items()}
        except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError):
            return {}

    def _save(self, comic: Comic, facts: dict[str, PageFacts]) -> None:
        path = self._path(comic)
        pages = {k: [list(f.lines), f"{f.fingerprint:x}"] for k, f in facts.items()}
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            partial = path.with_suffix(".tmp")
            partial.write_text(json.dumps({"version": _VERSION, "pages": pages}, ensure_ascii=False), "utf-8")
            os.replace(partial, path)
        except OSError:
            log.warning("Page analysis could not be saved")

    def analyze(
        self,
        comic: Comic,
        source: PageSource,
        pages: Sequence[Page],
        cancelled: Callable[[], bool] = lambda: False,
        progress: Callable[[int], None] = lambda done: None,
    ) -> dict[str, PageFacts]:
        """Facts for ``pages``. Pages read earlier come from the saved file."""
        wanted = {p.locator for p in pages}
        facts = self.known(comic)
        while not cancelled():
            with self._lock:  # one batch at a time, so two callers share the work
                facts |= self.known(comic)
                todo = [p for p in pages if p.locator not in facts]
                progress(len(pages) - len(todo))
                if not todo:
                    return {k: f for k, f in facts.items() if k in wanted}
                batch = todo[:_BATCH]
                prints: dict[str, int] = {}
                lines = page_text.read_pages(
                    [lambda p=page: self._picture(source, p, prints) for page in batch], cancelled
                )
                if cancelled():
                    break
                read = len(lines) == len(batch)
                for at, page in enumerate(batch):
                    if page.locator not in prints:
                        self._picture(source, page, prints)
                    facts[page.locator] = PageFacts(tuple(lines[at]) if read else (), prints[page.locator])
                if read:  # without a text reader the work is not remembered
                    self._save(comic, facts)
        return {}

    def _picture(self, source: PageSource, page: Page, prints: dict[str, int]) -> DecodedImage:
        try:
            decoded = self._processor.decode(source.read(page.locator), 0, page_text.HEIGHT)
            prints[page.locator] = fingerprint(decoded)
            return decoded
        except RiftPanelError:  # a damaged page has nothing to read
            prints[page.locator] = 0
            return DecodedImage(1, 1, b"\xff\xff\xff\xff")
