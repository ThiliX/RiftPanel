"""The bookshelf, the selected comic's details, and opening comics to read."""

from __future__ import annotations

import logging
import threading
import zlib
from collections.abc import Callable
from datetime import datetime, timedelta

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
from ...core.domain.enums import PageLayout, ReadingDirection
from ...core.domain.exceptions import LibraryError, RiftPanelError
from ...core.domain.books import find_books, split_location
from ...core.domain.elsewhere import GROUPS, places, search_words
from ...core.domain.stats import ReadingStats, pages_turned
from ...core.domain.webtoon import looks_like_webtoon
from ...core.domain.library import (
    Category,
    ComicSummary,
    ShelfItem,
    Reason,
    SortBy,
    Status,
    browse,
    in_series,
    picks,
    series_key,
    stack,
)
from ...core.domain.models import Comic, Page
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


_FIELDS: dict[bytes, Callable[[ShelfItem], object]] = {
    b"comicId": lambda i: i.comic.id,
    b"title": lambda i: i.title,
    b"issue": lambda i: "" if i.books else i.comic.issue_number,
    b"fraction": lambda i: sum(c.fraction for c in i.books or (i.comic,)) / (len(i.books) or 1),
    b"completed": lambda i: all(c.progress.completed for c in i.books or (i.comic,)),
    b"favorite": lambda i: all(c.favorite for c in i.books or (i.comic,)),
    b"cover": lambda i: cover_url(i.comic),
    b"books": lambda i: len(i.books),
}
_ROLES = {Qt.ItemDataRole.UserRole + i: name for i, name in enumerate(_FIELDS, start=1)}


class ComicListModel(QAbstractListModel):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.comics: list[ShelfItem] = []

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802, B008
        return 0 if parent.isValid() else len(self.comics)

    def roleNames(self) -> dict[int, QByteArray]:  # noqa: N802
        return {int(role): QByteArray(name) for role, name in _ROLES.items()}

    def data(self, index: QModelIndex, role: int = 0):
        field = _FIELDS.get(_ROLES.get(role, b""))
        return field(self.comics[index.row()]) if field and index.row() < len(self.comics) else None

    def show(self, comics: list[ShelfItem]) -> None:
        same_comics = [c.comic.id for c in comics] == [c.comic.id for c in self.comics]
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
        leave = key == "category" and self._series
        if leave or self._filters[key] != value:
            if leave:
                self._series = ""
            self._filters[key] = value
            self._show()

    return Property(str, lambda self: self._filters[key], write, notify=notify)


def elsewhere(title: str, series: str = "", issue: str = "", publisher: str = "") -> list[dict]:
    """Legal places to find a comic, grouped for the screen."""
    found = places(title, series, issue, publisher)
    return [
        {"heading": heading, "places": [{"name": p.name, "note": p.note, "url": p.url} for p in found if p.group == group]}
        for group, heading in GROUPS.items() if any(p.group == group for p in found)
    ]


class LibraryViewModel(QObject):
    changed = Signal()
    selectionChanged = Signal()
    placeSaved = Signal(int)  # a comic's reading place changed: comic id
    readerClosed = Signal()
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
        self._series = ""  # the series being looked into
        self._selected_id = 0
        self._request = 0
        self._busy = False
        self._ready.connect(self._on_ready)

        self.backs: Callable[[Comic, Page | None], Page | None] = lambda comic, cover: None
        self._position: tuple[int, int, bool] | None = None
        self._last_page: dict[int, int] = {}  # where each open comic was, to count the pages turned
        self._turned = 0  # pages read since the last save
        self._stats = ReadingStats()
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
            self._stats = self._service.stats()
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
        category = Category(f["category"])
        books = in_series(self._all, self._series)
        if self._series and len(books) < 2:
            self._series, books = "", []
        found = browse(
            books or self._all, Category.ALL if books else category, self._collection_id, f["search"],
            Status(f["status"]), SortBy(f["sort"]),
        )
        if books:  # always in reading order
            kept = {c.id for c in found}
            items = [ShelfItem(c) for c in books if c.id in kept]
        elif category in (Category.ALL, Category.RECENTLY_ADDED):
            items = stack(found, self._all)
        else:
            items = [ShelfItem(c) for c in found]
        self._model.show(items)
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
        if self._series:
            return in_series(self._all, self._series)[0].series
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
        back = self.backs(comic, summary.cover)
        back_url = ""
        if back is not None:
            self._loader.set_back(summary.id, CoverRef(summary.source_location, back))
            stamp = zlib.crc32(f"{summary.source_location}|{back}".encode())
            back_url = f"image://riftpanel/back/{summary.id}/{stamp}"
        return {
            "title": d.title, "series": d.series, "issue": d.issue_number, "volume": d.volume,
            "description": d.description, "pages": summary.page_count, "cover": cover_url(summary),
            "back": back_url, "aspect": summary.cover.aspect if summary.cover else 2 / 3,
            "favorite": summary.favorite, "completed": p.completed, "fraction": summary.fraction,
            "started": p.last_opened_at is not None, "page": p.current_page + 1,
            "opened": friendly_date(p.last_opened_at), "added": friendly_date(summary.created_at),
            "location": split_location(summary.source_location)[0],
            "books": len(find_books(comic.all_pages)) if not split_location(summary.source_location)[1] else 0,
            "direction": comic.reading_direction.value if comic.reading_direction else "",
            "layout": comic.layout.value if comic.layout else "",
            "looksLikeWebtoon": looks_like_webtoon(comic.pages),
            "elsewhere": elsewhere(d.title, d.series, d.issue_number),
            "lookFor": search_words(d.title, d.series, d.issue_number)[0],
        }

    def _home(self) -> list[dict]:
        note = {Reason.CONTINUE: "Continue reading", Reason.NEXT: "Next in the series",
                Reason.NEW: "Ready to read", Reason.AGAIN: "Finished"}
        action = {Reason.CONTINUE: "Continue reading", Reason.AGAIN: "Read again"}
        return [
            {
                "id": p.comic.id, "title": p.comic.title, "cover": cover_url(p.comic), "books": p.books,
                "wide": cover_url(p.comic).replace("/cover/", "/wide/"),
                "note": note[p.reason], "action": action.get(p.reason, "Start reading"),
                "fraction": p.comic.fraction if p.reason is Reason.CONTINUE else 0.0,
                "place": f"Page {min(p.comic.progress.current_page + 1, p.comic.page_count)} of {p.comic.page_count}"
                if p.reason is Reason.CONTINUE
                else f"{p.comic.page_count} page{'' if p.comic.page_count == 1 else 's'}",
            }
            for p in picks(self._all)
        ]

    def _stats_map(self) -> dict:
        s = self._stats
        today = self._service.today()
        return {
            "anything": s.anything, "pagesToday": s.pages_today, "pagesWeek": s.pages_week,
            "streak": s.streak, "bestStreak": s.best_streak, "finished": s.finished,
            "finishedThisYear": s.finished_this_year, "week": list(s.week),
            "days": ["MTWTFSS"[(today - timedelta(days=back)).weekday()] for back in range(6, -1, -1)],
        }

    home = Property("QVariantList", _home, notify=changed)
    stats = Property("QVariantMap", _stats_map, notify=changed)
    model = Property(QObject, lambda self: self._model, constant=True)
    warning = Property(str, lambda self: self._warning, constant=True)
    notice = Property(str, lambda self: self._notice, notify=noticeChanged)
    busy = Property(bool, lambda self: self._busy, notify=busyChanged)
    empty = Property(bool, lambda self: not self._all, notify=changed)
    total = Property(int, lambda self: len(self._all), notify=changed)
    reading = Property(int, lambda self: sum(c.status is Status.READING for c in self._all), notify=changed)
    count = Property(int, lambda self: self._model.rowCount(), notify=changed)
    heading = Property(str, _heading, notify=changed)
    inSeries = Property(bool, lambda self: bool(self._series), notify=changed)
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
        self._series = ""
        self._filters["category"] = "collection"
        self._show()

    @Slot(int)
    def select(self, comic_id: int) -> None:
        self._selected_id = comic_id
        self.selectionChanged.emit()

    @Slot(int)
    def openSeries(self, comic_id: int) -> None:  # noqa: N802
        """Look into the series this comic belongs to."""
        comic = next((c for c in self._all if c.id == comic_id), None)
        self._series = series_key(comic) if comic else ""
        self._show()

    @Slot()
    def leaveSeries(self) -> None:  # noqa: N802
        self._series = ""
        self._show()

    @Slot()
    def splitSelected(self) -> None:  # noqa: N802
        """Separate the selected comic into the books it holds."""
        ids: list[int] = []
        if self._try(lambda: ids.extend(self._service.split(self._selected_id))):
            self.show_split(ids[0])

    def show_split(self, first: int) -> None:
        self._filters |= {"category": "all", "search": "", "status": "any"}
        self._selected_id = 0
        self.refresh()
        self.openSeries(first)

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
        if self._try(lambda: self._service.set_completed(self._selected_id, completed)):
            self.placeSaved.emit(self._selected_id)
        self.refresh()

    @Slot(int, str)
    def setDirection(self, comic_id: int, direction: str) -> None:  # noqa: N802
        """"ltr", "rtl", or "" to follow the app's default."""
        chosen = ReadingDirection(direction) if direction else None
        if self._try(lambda: self._service.set_reading_direction(comic_id, chosen)):
            if comic_id == self._reader.property("comicId"):
                self._reader.set_direction(chosen)
        self.refresh()

    @Slot(int, str)
    def setLayout(self, comic_id: int, layout: str) -> None:  # noqa: N802
        """"book", "webtoon", or "" to decide from the shape of the pages."""
        chosen = PageLayout(layout) if layout else None
        if self._try(lambda: self._service.set_layout(comic_id, chosen)):
            if comic_id == self._reader.property("comicId"):
                self._reader.set_layout(chosen)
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
        self._read(comic_id)

    @Slot(int)
    def readCover(self, comic_id: int) -> None:  # noqa: N802
        """Open at the cover. The saved place stays until a page is turned."""
        self._read(comic_id, at_cover=True)

    def _read(self, comic_id: int, at_cover: bool = False) -> None:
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
            session = self._loader.open(comic, source)
            if not at_cover:
                self._reader.open(session, comic, page, comic_id)
                return
            summary = next((c for c in self._all if c.id == comic_id), None)
            done = summary is not None and summary.progress.completed
            self._reader.open(session, comic, 0, comic_id, True, 0 if done else page)

        # Listing also prepares archives for fast page reads.
        self._background(location, lambda source: source.list_entries(), start)

    @Slot(int)
    def readFromStart(self, comic_id: int) -> None:  # noqa: N802
        if self._try(lambda: self._service.restart(comic_id)):
            self.placeSaved.emit(comic_id)  # back to the start on the server too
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
        if comic_id in self._last_page:
            self._turned += pages_turned(self._last_page[comic_id], page)
        self._last_page[comic_id] = page
        self._position = (comic_id, page, at_end)
        self._saver.start()

    @Slot()
    def flush(self) -> None:
        self._saver.stop()
        position, self._position = self._position, None
        if position and self._try(lambda: self._service.save_position(*position)):
            self.placeSaved.emit(position[0])
        turned, self._turned = self._turned, 0
        if turned:
            self._try(lambda: self._service.record_pages(turned))

    @Slot()
    def _on_reader(self) -> None:
        if self._reader.property("isOpen"):  # where reading starts, so the first turn counts too
            self._last_page[self._reader.property("comicId")] = self._reader.first_page
            return
        self._last_page.clear()
        self.flush()
        self.refresh()
        self.readerClosed.emit()
