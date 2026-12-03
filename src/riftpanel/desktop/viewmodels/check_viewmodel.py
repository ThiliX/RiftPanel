"""Quietly checks the comic on the details screen for pages that don't belong."""

from __future__ import annotations

import logging
import threading

from PySide6.QtCore import Property, QObject, Signal, Slot

from ...core.application.services.library_service import LibraryService
from ...core.domain.exceptions import LibraryError, RiftPanelError
from ...core.domain.extras import Extra, find_back, find_extras
from ...core.domain.models import Comic, Page
from ...core.infrastructure.cache.credits_store import CreditsStore, credits_key
from ...core.infrastructure.sources.factory import open_source
from ...core.infrastructure.text.page_analysis import PageAnalyzer
from .library_viewmodel import LibraryViewModel

log = logging.getLogger(__name__)


class CheckViewModel(QObject):
    changed = Signal()
    _found = Signal(object, object, object)  # comic, extras, back: worker thread -> UI thread

    def __init__(
        self,
        service: LibraryService,
        library: LibraryViewModel,
        analyzer: PageAnalyzer,
        backs: CreditsStore,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._service, self._library, self._analyzer, self._backs = service, library, analyzer, backs
        self._results: dict[str, tuple[list[Extra], str]] = {}
        self._tried: set[str] = set()
        self._comic: Comic | None = None
        self._busy = False
        self._stop = threading.Event()
        self._found.connect(self._on_found)
        library.backs = self.back
        library.selectionChanged.connect(self._select)

    def back(self, comic: Comic, cover: Page | None) -> Page | None:
        """The user's choice, or a page that really looks like a back cover."""
        chosen = (
            self._backs.get(comic)
            or self._results.get(credits_key(comic), ([], ""))[1]
            or find_back(comic.pages, {})
        )
        front = cover.locator if cover else ""
        return next((p for p in comic.pages if p.locator == chosen != front), None)

    @Slot()
    def _select(self) -> None:
        comic_id = self._library.property("selectedId")
        if not comic_id:
            return
        try:
            self._comic = self._service.get(comic_id)
        except LibraryError:
            self._comic = None
        self.changed.emit()
        if self._comic is not None and not self._busy and credits_key(self._comic) not in self._tried:
            self._start(self._comic)

    def _start(self, comic: Comic) -> None:
        self._busy = True
        self._tried.add(credits_key(comic))

        def work() -> None:
            extras, back = None, ""
            try:
                source = open_source(comic.source_location)
                try:
                    source.list_entries()
                    facts = self._analyzer.analyze(comic, source, comic.all_pages, self._stop.is_set)
                finally:
                    source.close()
                if facts:
                    extras, back = find_extras(comic.all_pages, facts), find_back(comic.all_pages, facts)
            except RiftPanelError as error:
                log.info("Pages not checked: %s", error)
            except Exception:
                log.exception("Pages not checked")
            try:
                if not self._stop.is_set():
                    self._found.emit(comic, extras, back)
            except RuntimeError:
                pass  # the app is closing

        threading.Thread(target=work, name="check", daemon=True).start()

    @Slot(object, object, object)
    def _on_found(self, comic: Comic, extras: list[Extra] | None, back: str) -> None:
        self._busy = False
        if extras is not None:
            self._results[credits_key(comic)] = (extras, back)
        self._library.selectionChanged.emit()  # shows it, and checks the next comic

    def _count(self) -> int:
        if self._comic is None:
            return 0
        extras, _ = self._results.get(credits_key(self._comic), ([], ""))
        here = {p.locator for p in self._comic.pages}
        return sum(e.locator in here for e in extras)

    def shutdown(self) -> None:
        self._stop.set()

    count = Property(int, _count, notify=changed)
