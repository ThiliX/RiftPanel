"""Serves decoded pages and thumbnails for open comics, with caching and preloading."""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass

from ...application.ports.page_source import PageSource
from ...domain.exceptions import RiftPanelError, SourceUnavailableError
from ...domain.models import Comic, Page
from ...domain.webtoon import SLICE
from ..cache.lru_cache import LruCache
from ..cache.thumbnail_cache import ThumbnailDiskCache
from ..sources.factory import open_source
from .processor import DecodedImage, PillowImageProcessor

log = logging.getLogger(__name__)

THUMBNAIL_BOX = (240, 360)
COVER_BOX = (480, 720)
WIDE_BOX = (1300, 2000)  # fills the home page


@dataclass(frozen=True, slots=True)
class _OpenComic:
    comic: Comic
    source: PageSource


@dataclass(frozen=True, slots=True)
class CoverRef:
    """Where a library comic's cover picture comes from."""

    location: str
    page: Page


class PageLoader:
    """Comics get a session id, so late requests for a closed comic are harmless."""

    def __init__(
        self,
        processor: PillowImageProcessor,
        thumbnails: ThumbnailDiskCache,
        memory_bytes: int = 320 * 1024 * 1024,
    ) -> None:
        self._processor = processor
        self._thumbnails = thumbnails
        self._cache: LruCache[DecodedImage] = LruCache(memory_bytes)
        self._open: dict[int, _OpenComic] = {}
        self._covers: dict[int, CoverRef] = {}
        self._backs: dict[int, CoverRef] = {}
        self._lock = threading.Lock()
        self._next_session = 1
        self._pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="preload")
        self._pending: list[Future[None]] = []

    def open(self, comic: Comic, source: PageSource) -> int:
        with self._lock:
            session = self._next_session
            self._next_session += 1
            self._open[session] = _OpenComic(comic, source)
        return session

    def set_memory_limit(self, megabytes: int) -> None:
        self._cache.resize(megabytes * 1024 * 1024)

    def replace_comic(self, session: int, comic: Comic) -> None:
        """Swap in an edited page list that reads from the same source."""
        with self._lock:
            entry = self._open.get(session)
            if entry is not None:
                self._open[session] = _OpenComic(comic, entry.source)

    def close(self, session: int) -> None:
        with self._lock:
            entry = self._open.pop(session, None)
        self._cancel_pending()
        if entry:
            entry.source.close()
            self._cache.clear()

    def _entry(self, session: int, index: int) -> _OpenComic:
        with self._lock:
            entry = self._open.get(session)
        if entry is None or not 0 <= index < len(entry.comic.pages):
            raise SourceUnavailableError("This page is no longer open.")
        return entry

    def page(
        self, session: int, index: int, width: int = 0, height: int = 0, rotation: int | None = None
    ) -> DecodedImage:
        """``rotation`` overrides the page's own rotation."""
        entry = self._entry(session, index)
        page = entry.comic.pages[index]
        turn = page.rotation if rotation is None else rotation
        # Keyed by file, not position, because pages can be rearranged.
        key = (session, page.locator, turn, width, height)
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        data = entry.source.read(page.locator)
        image = self._processor.decode(data, width, height, turn)
        self._cache.put(key, image)
        return image

    def strip(self, session: int, index: int, width: int, part: int) -> DecodedImage:
        """One slice of a page decoded to ``width``, for webtoons: rows from ``part * SLICE``."""
        image = self.page(session, index, width, 0)
        top = part * SLICE
        bottom = min(image.height, top + SLICE)
        if top >= bottom:
            raise RiftPanelError("That part of the page doesn't exist.")
        row = image.width * 4
        return DecodedImage(image.width, bottom - top, image.rgba[top * row:bottom * row])

    def thumbnail(self, session: int, index: int, rotation: int | None = None) -> DecodedImage:
        entry = self._entry(session, index)
        page = entry.comic.pages[index]
        turn = page.rotation if rotation is None else rotation
        key = "|".join(
            map(str, (entry.comic.source_location, page.locator, page.file_size, page.width, page.height, turn))
        )
        cached = self._thumbnails.get(key)
        if cached is not None:
            return cached
        image = self._processor.decode(entry.source.read(page.locator), *THUMBNAIL_BOX, turn)
        self._thumbnails.put(key, image)
        return image

    def set_covers(self, covers: dict[int, CoverRef]) -> None:
        with self._lock:
            self._covers = covers

    def set_back(self, comic_id: int, back: CoverRef) -> None:
        with self._lock:
            self._backs[comic_id] = back

    def cover(self, comic_id: int, back: bool = False, wide: bool = False) -> DecodedImage:
        """A library cover. Once cached it works even if the comic's files are missing."""
        with self._lock:
            ref = (self._backs if back else self._covers).get(comic_id)
        if ref is None:
            raise SourceUnavailableError("This comic has no cover.")
        page = ref.page
        # Keyed by content where possible, so relinking a comic keeps its cover.
        identity = page.checksum or f"{ref.location}|{page.locator}|{page.file_size}"
        key = f"{'wide' if wide else 'cover'}|{identity}|{page.rotation}"
        cached = self._thumbnails.get(key)
        if cached is not None:
            return cached
        source = open_source(ref.location)
        try:
            image = self._processor.decode(source.read(page.locator), *(WIDE_BOX if wide else COVER_BOX), page.rotation)
        finally:
            source.close()
        self._thumbnails.put(key, image)
        return image

    def preload(self, session: int, indexes: Iterable[int], width: int, height: int) -> None:
        """Decode pages ahead of time, in the order given; replaces older requests."""
        self._cancel_pending()
        try:
            self._pending = [
                self._pool.submit(self._preload_one, session, index, width, height)
                for index in indexes
            ]
        except RuntimeError:  # shutting down
            self._pending = []

    def _preload_one(self, session: int, index: int, width: int, height: int) -> None:
        try:
            self.page(session, index, width, height)
        except RiftPanelError as error:
            log.info("Preload of page %d failed: %s", index, error)

    def _cancel_pending(self) -> None:
        for future in self._pending:
            future.cancel()
        self._pending = []

    def shutdown(self) -> None:
        self._cancel_pending()
        self._pool.shutdown(wait=True, cancel_futures=True)
        for session in list(self._open):
            self.close(session)
