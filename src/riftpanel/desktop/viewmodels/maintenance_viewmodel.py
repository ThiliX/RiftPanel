"""Image cache and missing-file checks shown in Settings."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from ...core.application.services.library_service import LibraryService
from ...core.domain.books import split_location
from ...core.domain.exceptions import LibraryError
from ...core.infrastructure.cache.thumbnail_cache import ThumbnailDiskCache
from ...core.infrastructure.imaging.page_loader import PageLoader
from .settings_viewmodel import SettingsViewModel

log = logging.getLogger(__name__)


def _exists(location: str) -> bool:
    try:
        return Path(split_location(location)[0]).exists()
    except (OSError, ValueError):
        return False


class MaintenanceViewModel(QObject):
    changed = Signal()
    _done = Signal(object)  # callback: worker thread -> UI thread

    def __init__(
        self,
        service: LibraryService,
        loader: PageLoader,
        thumbnails: ThumbnailDiskCache,
        settings: SettingsViewModel,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._service = service
        self._loader = loader
        self._thumbnails = thumbnails
        self._settings = settings
        self._size = 0
        self._missing: list[dict] = []
        self._result = ""
        self._busy = False
        self._done.connect(self._finish)
        settings.changed.connect(self._apply)
        self._apply()

    @Slot()
    def _apply(self) -> None:
        self._loader.set_memory_limit(self._settings.value("cache_mb"))

    def _run(self, work: Callable[[], Callable[[], None]]) -> None:
        """Run ``work`` on a thread, then the function it returns on the UI thread."""
        if self._busy:
            return
        self._busy = True
        self.changed.emit()

        def job() -> None:
            try:
                after = work()
            except Exception:
                log.exception("Background job failed")
                after = None
            try:
                self._done.emit(after)
            except RuntimeError:
                pass  # the app is closing

        threading.Thread(target=job, name="maintenance", daemon=True).start()

    @Slot(object)
    def _finish(self, after: Callable[[], None] | None) -> None:
        self._busy = False
        if after:
            after()
        self.changed.emit()

    def _set_size(self, size: int) -> None:
        self._size = size

    @Slot()
    def measure(self) -> None:
        def work():
            size = self._thumbnails.size()
            return lambda: self._set_size(size)

        self._run(work)

    @Slot()
    def clearPreviews(self) -> None:  # noqa: N802
        def work():
            self._thumbnails.clear()
            size = self._thumbnails.size()
            return lambda: self._set_size(size)

        self._run(work)

    @Slot()
    def checkFiles(self) -> None:  # noqa: N802
        try:
            comics = [(c.id, c.title, c.source_location) for c in self._service.summaries()]
        except LibraryError as error:
            self._result = str(error)
            self.changed.emit()
            return

        def work():
            missing = [{"id": i, "title": t} for i, t, where in comics if not _exists(where)]

            def show() -> None:
                self._missing = missing
                count = len(missing)
                self._result = (
                    "All your comic files are in place." if not count
                    else f"{count} {'comic is' if count == 1 else 'comics are'} missing."
                    " Open one, then use Find folder or Find comic file."
                )

            return show

        self._run(work)

    previewSize = Property(str, lambda self: f"{self._size / 1048576:.1f} MB", notify=changed)
    missing = Property("QVariantList", lambda self: self._missing, notify=changed)
    result = Property(str, lambda self: self._result, notify=changed)
    busy = Property(bool, lambda self: self._busy, notify=changed)
