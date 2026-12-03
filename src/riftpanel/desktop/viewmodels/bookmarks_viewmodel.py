"""Bookmarks of the comic being read."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Property, QObject, Signal, Slot

from ...core.application.services.library_service import LibraryService
from ...core.domain.exceptions import LibraryError
from ...core.domain.library import Bookmark
from .reader_viewmodel import ReaderViewModel


class BookmarksViewModel(QObject):
    changed = Signal()
    failed = Signal(str)

    def __init__(
        self, service: LibraryService, reader: ReaderViewModel, parent: QObject | None = None
    ) -> None:
        super().__init__(parent)
        self._service = service
        self._reader = reader
        self._marks: list[Bookmark] = []
        self._revision = 0
        reader.comicChanged.connect(self._load)
        reader.spreadChanged.connect(self.changed)

    def _try(self, action: Callable[[], object]) -> bool:
        try:
            action()
            return True
        except LibraryError as error:
            self.failed.emit(str(error))
            return False

    @Slot()
    def _load(self) -> None:
        comic_id = self._reader.property("comicId")
        self._marks = []
        if comic_id:
            self._try(lambda: self._marks.extend(self._service.bookmarks(comic_id)))
        self._revision += 1
        self.changed.emit()

    def _items(self) -> list[dict]:
        return [{"id": m.id, "page": m.page, "label": m.label} for m in self._marks]

    def _here(self) -> bool:
        shown = self._reader.shown_pages
        return any(mark.page in shown for mark in self._marks)

    items = Property("QVariantList", _items, notify=changed)
    here = Property(bool, _here, notify=changed)
    revision = Property(int, lambda self: self._revision, notify=changed)

    @Slot(int, result=bool)
    def isMarked(self, page: int) -> bool:  # noqa: N802
        return any(mark.page == page for mark in self._marks)

    @Slot()
    def toggle(self) -> None:
        comic_id, pages = self._reader.property("comicId"), self._reader.shown_pages
        if comic_id and pages:
            self._try(lambda: self._service.toggle_bookmark(comic_id, pages))
            self._load()

    @Slot(int, str, result=bool)
    def setLabel(self, bookmark_id: int, label: str) -> bool:  # noqa: N802
        done = self._try(lambda: self._service.label_bookmark(bookmark_id, label))
        self._load()
        return done

    @Slot(int)
    def remove(self, bookmark_id: int) -> None:
        self._try(lambda: self._service.remove_bookmark(bookmark_id))
        self._load()
