"""Credits of the comic shown on the details screen."""

from __future__ import annotations

import logging
import threading

from PySide6.QtCore import Property, QObject, Signal, Slot

from ...core.application.services.credits_service import find_credits
from ...core.application.services.library_service import LibraryService
from ...core.domain.credits import from_text, to_text
from ...core.domain.exceptions import LibraryError, RiftPanelError
from ...core.domain.models import Comic
from ...core.infrastructure.cache.credits_store import CreditsStore
from ...core.infrastructure.sources.factory import open_source
from ...core.infrastructure.text.page_analysis import PageAnalyzer
from .library_viewmodel import LibraryViewModel

log = logging.getLogger(__name__)


class CreditsViewModel(QObject):
    changed = Signal()
    _found = Signal(object, object)  # comic, text or None: worker thread -> UI thread

    def __init__(
        self, service: LibraryService, library: LibraryViewModel, store: CreditsStore,
        analyzer: PageAnalyzer, parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._service, self._library, self._store, self._analyzer = service, library, store, analyzer
        self._comic: Comic | None = None
        self._text = ""
        self._busy = False
        self._failed: set[str] = set()  # not tried again until asked
        self._stop = threading.Event()
        self._found.connect(self._on_found)
        library.selectionChanged.connect(self._select)

    @Slot()
    def _select(self) -> None:
        comic_id = self._library.property("selectedId")
        if not comic_id:
            return
        try:
            self._comic = self._service.get(comic_id)
        except LibraryError:
            self._comic = None
        self._show()
        if self._comic and self._store.get(self._comic) is None \
                and self._comic.source_location not in self._failed:
            self._scan()

    def _show(self) -> None:
        self._text = (self._store.get(self._comic) or "") if self._comic else ""
        self.changed.emit()

    def _scan(self) -> None:
        if self._busy or self._comic is None:  # the next comic waits its turn
            return
        self._busy = True
        self.changed.emit()
        comic = self._comic

        def text_of(source, pages):
            facts = self._analyzer.analyze(comic, source, pages, self._stop.is_set)
            return [list(facts[p.locator].lines) for p in pages if p.locator in facts]

        def work() -> None:
            text = None
            try:
                source = open_source(comic.source_location)
                try:
                    source.list_entries()
                    text = to_text(find_credits(comic, source, text_of))
                finally:
                    source.close()
            except RiftPanelError as error:
                log.info("Credits not read: %s", error)
            except Exception:
                log.exception("Credits not read")
            try:
                if not self._stop.is_set():
                    self._found.emit(comic, text)
            except RuntimeError:
                pass  # the app is closing

        threading.Thread(target=work, name="credits", daemon=True).start()

    @Slot(object, object)
    def _on_found(self, comic: Comic, text: str | None) -> None:
        self._busy = False
        if text is None:
            self._failed.add(comic.source_location)
        else:
            self._store.put(comic, text)
        self._show()
        self._select()  # another comic may have been chosen meanwhile

    @Slot()
    def scanAgain(self) -> None:  # noqa: N802
        self._scan()

    @Slot(str)
    def save(self, text: str) -> None:
        if self._comic:
            self._store.put(self._comic, to_text(from_text(text)))
            self._show()

    def shutdown(self) -> None:
        self._stop.set()

    items = Property(
        "QVariantList",
        lambda self: [{"role": role, "names": ", ".join(names)} for role, names in from_text(self._text)],
        notify=changed,
    )
    text = Property(str, lambda self: self._text, notify=changed)
    busy = Property(bool, lambda self: self._busy, notify=changed)
