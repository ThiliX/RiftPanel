"""The bookshelf, the selected comic's details, and opening comics to read."""

from __future__ import annotations

import logging
import threading
import zlib
from collections.abc import Callable
from datetime import datetime

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QByteArray,
    QModelIndex,
    QObject,
    Qt,
    QTimer,
    QUrl,
    Signal,
    Slot,
)

from ...core.application.ports.page_source import PageSource
from ...core.application.services.library_service import LibraryService
from ...core.domain.enums import ReadingDirection
from ...core.domain.exceptions import LibraryError, RiftPanelError
from ...core.domain.library import Category, ComicSummary, SortBy, Status, browse
from ...core.domain.models import Comic
from ...core.infrastructure.imaging.page_loader import CoverRef, PageLoader
from ...core.infrastructure.sources.factory import open_source
from .reader_viewmodel import ReaderViewModel

log = logging.getLogger(__name__)


def cover_url(comic: ComicSummary) -> str:
    """Changes whenever the picture would, so QML never shows a stale cover."""
    if comic.cover is None:
        return ""
    stamp = zlib.crc32(f"{comic.source_location}|{comic.cover}".encode())
    return f"image://riftpanel/cover/{comic.id}/{stamp}"


def friendly_date(text: str | None) -> str:
    if not text:
        return ""
    moment = datetime.fromisoformat(text).astimezone()
    return f"{moment.day} {moment:%b %Y}"


_FIELDS: dict[bytes, Callable[[ComicSummary], object]] = {
    b"comicId": lambda c: c.id,
    b"title": lambda c: c.title,
    b"issue": lambda c: c.issue_number,
    b"fraction": lambda c: c.fraction,
    b"completed": lambda c: c.progress.completed,
    b"favorite": lambda c: c.favorite,
    b"cover": cover_url,
}
_ROLES = {Qt.ItemDataRole.UserRole + i: name for i, name in enumerate(_FIELDS, start=1)}


class ComicListModel(QAbstractListModel):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.comics: list[ComicSummary] = []

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802, B008
        return 0 if parent.isValid() else len(self.comics)

    def roleNames(self) -> dict[int, QByteArray]:  # noqa: N802
        return {int(role): QByteArray(name) for role, name in _ROLES.items()}

    def data(self, index: QModelIndex, role: int = 0):
        field = _FIELDS.get(_ROLES.get(role, b""))
        return field(self.comics[index.row()]) if field and index.row() < len(self.comics) else None

    def show(self, comics: list[ComicSummary]) -> None:
        same_comics = [c.id for c in comics] == [c.id for c in self.comics]
        if same_comics:
            self.comics = comics
            if comics:
                self.dataChanged.emit(self.index(0), self.index(len(comics) - 1))
        else:
            self.beginResetModel()
            self.comics = comics
            self.endResetModel()


def _filter(key: str, notify: Signal) -> Property:
    def write(self, value) -> None:
        if self._filters[key] != value:
            self._filters[key] = value
            self._show()

    return Property(str, lambda self: self._filters[key], write, notify=notify)


class LibraryViewModel(QObject):
    changed = Signal()
    selectionChanged = Signal()
    noticeChanged = Signal()
    busyChanged = Signal()

    _ready = Signal(int, object)  # request, callback: worker thread -> UI thread

    def __init__(
        self,
        service: LibraryService,
        loader: PageLoader,
        reader: ReaderViewModel,
        warning: str = "",
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._service = service
        self._loader = loader
        self._reader = reader
        self._warning = warning
        self._notice = ""
        self._model = ComicListModel(self)
        self._all: list[ComicSummary] = []
        self._collections: list = []
        self._filters = {"category": "all", "search": "", "status": "any", "sort": "title"}
        self._collection_id = 0
        self._selected_id = 0
        self._request = 0
        self._busy = False
        self._ready.connect(self._on_ready)

        self._position: tuple[int, int, bool] | None = None
        self._saver = QTimer(self, singleShot=True, interval=400)
        self._saver.timeout.connect(self.flush)
        reader.positionChanged.connect(self._on_position)
        reader.comicChanged.connect(self._on_reader)
        self.refresh()

    # -- showing ----------------------------------------------------------------
    def _try(self, action: Callable[[], object]) -> bool:
        try:
            action()
            return True
        except RiftPanelError as error:
            self.notify(str(error))
            return False

    def notify(self, message: str) -> None:
        self._notice = message
        self.noticeChanged.emit()

    @Slot()
    def refresh(self) -> None:
        try:
            self._all = self._service.summaries()
            self._collections = self._service.collections()
        except LibraryError as error:
            self.notify(str(error))
            return
        self._loader.set_covers(
            {c.id: CoverRef(c.source_location, c.cover) for c in self._all if c.cover}
        )
        if self._selected_id and self._summary() is None:
            self._selected_id = 0
        if self._collection_id and all(c.id != self._collection_id for c in self._collections):
            self._collection_id = 0
            self._filters["category"] = "all"
        self._show()
        self.selectionChanged.emit()

    def _show(self) -> None:
        f = self._filters
        self._model.show(
            browse(
                self._all, Category(f["category"]), self._collection_id, f["search"],
                Status(f["status"]), SortBy(f["sort"]),
            )
        )
        self.changed.emit()

    def _summary(self) -> ComicSummary | None:
        return next((c for c in self._all if c.id == self._selected_id), None)

    def _collection_list(self) -> list[dict]:
        chosen = summary.collections if (summary := self._summary()) else frozenset()
        return [
            {"id": c.id, "name": c.name, "count": c.comic_count, "member": c.id in chosen}
            for c in self._collections
        ]

    def _heading(self) -> str:
        if self._filters["category"] == "collection":
            return next((c.name for c in self._collections if c.id == self._collection_id), "")
        return {
            "all": "All comics", "added": "Recently added", "read": "Recently read",
            "reading": "Currently reading", "completed": "Completed", "favorites": "Favorites",
        }[self._filters["category"]]

    def _detail(self) -> dict:
        summary = self._summary()
        if summary is None:
            return {}
        try:
            comic = self._service.get(summary.id)
        except LibraryError:
            return {}
        d, p = comic.details, summary.progress
        return {
            "title": d.title, "series": d.series, "issue": d.issue_number, "volume": d.volume,
            "description": d.description, "pages": summary.page_count, "cover": cover_url(summary),
            "favorite": summary.favorite, "completed": p.completed, "fraction": summary.fraction,
            "started": p.last_opened_at is not None, "page": p.current_page + 1,
            "opened": friendly_date(p.last_opened_at), "added": friendly_date(summary.created_at),
            "location": summary.source_location,
            "direction": comic.reading_direction.value if comic.reading_direction else "",
        }

    model = Property(QObject, lambda self: self._model, constant=True)
    warning = Property(str, lambda self: self._warning, constant=True)
    notice = Property(str, lambda self: self._notice, notify=noticeChanged)
    busy = Property(bool, lambda self: self._busy, notify=busyChanged)
    empty = Property(bool, lambda self: not self._all, notify=changed)
    total = Property(int, lambda self: len(self._all), notify=changed)
    count = Property(int, lambda self: self._model.rowCount(), notify=changed)
    heading = Property(str, _heading, notify=changed)
    collections = Property("QVariantList", _collection_list, notify=selectionChanged)
    collectionId = Property(int, lambda self: self._collection_id, notify=changed)
    selectedId = Property(int, lambda self: self._selected_id, notify=selectionChanged)
    detail = Property("QVariantMap", _detail, notify=selectionChanged)
    category = _filter("category", changed)
    search = _filter("search", changed)
    status = _filter("status", changed)
    sort = _filter("sort", changed)

    @Slot()
    def clearNotice(self) -> None:  # noqa: N802
        self.notify("")

    @Slot(int)
    def showCollection(self, collection_id: int) -> None:  # noqa: N802
        self._collection_id = collection_id
        self._filters["category"] = "collection"
        self._show()

    @Slot(int)
    def select(self, comic_id: int) -> None:
        self._selected_id = comic_id
        self.selectionChanged.emit()

    @Slot(int)
    def show_existing(self, comic_id: int) -> None:
        self.select(comic_id)
        self.notify("This comic is already in your library.")

    # -- changing ----------------------------------------------------------------
    @Slot(int, bool)
    def setFavorite(self, comic_id: int, favorite: bool) -> None:  # noqa: N802
        self._try(lambda: self._service.set_favorite(comic_id, favorite))
        self.refresh()

    @Slot(bool)
    def setCompleted(self, completed: bool) -> None:  # noqa: N802
        self._try(lambda: self._service.set_completed(self._selected_id, completed))
        self.refresh()

    @Slot(int, str)
    def setDirection(self, comic_id: int, direction: str) -> None:  # noqa: N802
        """"ltr", "rtl", or "" to follow the app's default."""
        chosen = ReadingDirection(direction) if direction else None
        if self._try(lambda: self._service.set_reading_direction(comic_id, chosen)):
            if comic_id == self._reader.property("comicId"):
                self._reader.set_direction(chosen)
        self.refresh()

    @Slot()
    def removeSelected(self) -> None:  # noqa: N802
        self._try(lambda: self._service.remove(self._selected_id))
        self.refresh()

    @Slot(str, result=bool)
    def addCollection(self, name: str) -> bool:  # noqa: N802
        done = self._try(lambda: self._service.add_collection(name))
        self.refresh()
        return done

    @Slot(int, str, result=bool)
    def renameCollection(self, collection_id: int, name: str) -> bool:  # noqa: N802
        done = self._try(lambda: self._service.rename_collection(collection_id, name))
        self.refresh()
        return done

    @Slot(int)
    def removeCollection(self, collection_id: int) -> None:  # noqa: N802
        self._try(lambda: self._service.remove_collection(collection_id))
        self.refresh()

    @Slot(int, bool)
    def setMember(self, collection_id: int, member: bool) -> None:  # noqa: N802
        self._try(lambda: self._service.set_membership(collection_id, self._selected_id, member))
        self.refresh()

    # -- opening and relinking: files are touched on a worker thread ------------------
    def _background(self, location: str, check, done) -> None:
        """Open a source, run ``check(source)`` there, then ``done(source)`` on the UI thread."""
        self._request += 1
        request = self._request
        self._set_busy(True)

        def work() -> None:
            source: PageSource | None = None
            try:
                source = open_source(location)
                check(source)
                opened = source
                self._ready.emit(request, (opened, lambda: done(opened)))
                return
            except RiftPanelError as error:
                message = str(error)
            except Exception:
                log.exception("Could not open %s", location)
                message = "Something went wrong while opening this comic."
            if source is not None:
                source.close()
            self._ready.emit(request, (None, lambda: self.notify(message)))

        threading.Thread(target=work, name="open", daemon=True).start()

    @Slot(int, object)
    def _on_ready(self, request: int, result) -> None:
        source, action = result
        if request != self._request:
            if source is not None:
                source.close()
            return
        self._set_busy(False)
        action()

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.busyChanged.emit()

    @Slot(int)
    def read(self, comic_id: int) -> None:
        """Continue a comic where it was left."""
        try:
            location = self._service.get(comic_id).source_location
        except LibraryError as error:
            self.notify(str(error))
            return

        def start(source: PageSource) -> None:
            try:
                comic, page = self._service.open(comic_id)
            except RiftPanelError as error:
                source.close()
                self.notify(str(error))
                return
            self._selected_id = comic_id
            self.notify("")
            self._reader.open(self._loader.open(comic, source), comic, page, comic_id)

        # Listing also prepares archives for fast page reads.
        self._background(location, lambda source: source.list_entries(), start)

    @Slot(int)
    def readFromStart(self, comic_id: int) -> None:  # noqa: N802
        if self._try(lambda: self._service.restart(comic_id)):
            self.read(comic_id)

    @Slot(QUrl)
    def relink(self, url: QUrl) -> None:
        """Find the selected comic's files at a new place."""
        comic_id = self._selected_id
        comic: list[Comic] = []
        if not self._try(lambda: comic.append(self._service.get(comic_id))):
            return

        def finish(source: PageSource) -> None:
            if self._try(lambda: self._service.relink(comic_id, source)):
                self.notify("Found it. This comic is linked again.")
            source.close()
            self.refresh()

        self._background(
            url.toLocalFile(), lambda source: self._service.check_same_comic(comic[0], source), finish
        )

    # -- progress -----------------------------------------------------------------
    @Slot(int, int, bool)
    def _on_position(self, comic_id: int, page: int, at_end: bool) -> None:
        self._position = (comic_id, page, at_end)
        self._saver.start()

    @Slot()
    def flush(self) -> None:
        self._saver.stop()
        position, self._position = self._position, None
        if position:
            self._try(lambda: self._service.save_position(*position))

    @Slot()
    def _on_reader(self) -> None:
        if not self._reader.property("isOpen"):
            self.flush()
            self.refresh()
