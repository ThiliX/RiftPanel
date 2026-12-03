"""Looks for pages that aren't part of the story, for the user to review."""

from __future__ import annotations

import logging
import threading

from PySide6.QtCore import Property, QObject, Signal, Slot

from ...core.domain.exceptions import RiftPanelError
from ...core.domain.extras import find_extras
from ...core.infrastructure.sources.factory import open_source
from ...core.infrastructure.text.page_analysis import PageAnalyzer
from .import_viewmodel import ImportViewModel

log = logging.getLogger(__name__)


class ExtrasViewModel(QObject):
    changed = Signal()
    ready = Signal()  # the user asked to review, and there is something to show
    _progressed = Signal(int, int)
    _found = Signal(int, object)  # scan, {source index: reason} or None: worker thread -> UI thread

    def __init__(self, importer: ImportViewModel, analyzer: PageAnalyzer, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._importer = importer
        self._organizer = importer.property("organizer")
        self._analyzer = analyzer
        self._wanted = False
        self._scan_id = 0
        self._stop = threading.Event()
        self._state = "idle"  # idle, scanning, done or failed
        self._done = self._total = 0
        self._reasons: dict[int, str] = {}
        self._kept: set[int] = set()
        self._progressed.connect(self._on_progress)
        self._found.connect(self._on_found)
        importer.stateChanged.connect(self._on_importer)
        self._organizer.pagesChanged.connect(self.changed)

    @Slot()
    def _on_importer(self) -> None:
        state = self._importer.property("state")
        if state == "review" and self._state == "idle":
            self._scan()
        elif state in ("idle", "error"):
            self._wanted = False
            if self._state != "idle":
                self.cancel()

    @Slot()
    def cancel(self) -> None:
        self._stop.set()
        self._scan_id += 1
        self._reasons, self._kept = {}, set()
        self._state = "idle"
        self.changed.emit()

    @Slot()
    def review(self) -> None:
        """Show what was found, searching first if needed."""
        if self._state == "done" and self._shown():
            self.ready.emit()
            return
        self._wanted = True
        if self._state != "scanning":
            self._scan()

    @Slot(int)
    def editAndReview(self, comic_id: int) -> None:  # noqa: N802
        self._importer.edit(comic_id)
        self._wanted = self._importer.property("state") != "error"

    def _scan(self) -> None:
        comic = self._importer.comic
        if comic is None:
            return
        self.cancel()
        stop = self._stop = threading.Event()
        scan_id, pages = self._scan_id, comic.all_pages
        self._done, self._total, self._state = 0, len(pages), "scanning"
        self.changed.emit()

        def work() -> None:
            result = None
            try:
                source = open_source(comic.source_location)
                try:
                    source.list_entries()
                    facts = self._analyzer.analyze(
                        comic, source, pages, stop.is_set, lambda done: self._progressed.emit(scan_id, done)
                    )
                finally:
                    source.close()
                place = {page.locator: i for i, page in enumerate(pages)}
                result = {place[e.locator]: e.reason for e in find_extras(pages, facts)}
            except RiftPanelError as error:
                log.info("Extra pages not searched: %s", error)
            except RuntimeError:
                return  # the app is closing
            except Exception:
                log.exception("Extra pages not searched")
            try:
                if not stop.is_set():
                    self._found.emit(scan_id, result)
            except RuntimeError:
                pass

        threading.Thread(target=work, name="extras", daemon=True).start()

    @Slot(int, int)
    def _on_progress(self, scan_id: int, done: int) -> None:
        if scan_id == self._scan_id:
            self._done = done
            self.changed.emit()

    @Slot(int, object)
    def _on_found(self, scan_id: int, result: dict[int, str] | None) -> None:
        if scan_id != self._scan_id:
            return
        self._state = "failed" if result is None else "done"
        self._reasons = result or {}
        self.changed.emit()
        if self._wanted and self._shown():
            self.ready.emit()
        self._wanted = False

    def _shown(self) -> list[dict]:
        """Found pages still in the comic, in reading order."""
        arrangement = self._organizer.model_arrangement
        if arrangement is None:
            return []
        return [
            {"source": item.source, "turn": item.rotation, "number": at + 1,
             "reason": self._reasons[item.source], "chosen": item.source not in self._kept}
            for at, item in enumerate(arrangement.items) if item.source in self._reasons
        ]

    @Slot(int)
    def toggle(self, source: int) -> None:
        self._kept ^= {source}
        self.changed.emit()

    @Slot()
    def leaveOut(self) -> None:  # noqa: N802
        self._organizer.remove_sources({p["source"] for p in self._shown() if p["chosen"]})

    def shutdown(self) -> None:
        self._stop.set()

    state = Property(str, lambda self: self._state, notify=changed)
    done = Property(int, lambda self: self._done, notify=changed)
    total = Property(int, lambda self: self._total, notify=changed)
    pages = Property("QVariantList", _shown, notify=changed)
    count = Property(int, lambda self: len(self._shown()), notify=changed)
    chosen = Property(int, lambda self: sum(p["chosen"] for p in self._shown()), notify=changed)
