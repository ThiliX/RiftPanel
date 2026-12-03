"""What the bookshelf shows, and how it is filtered and sorted."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

from .models import Page
from .ordering import natural_text_key

RECENT_LIMIT = 30


class Category(str, Enum):
    ALL = "all"
    RECENTLY_ADDED = "added"
    RECENTLY_READ = "read"
    READING = "reading"
    COMPLETED = "completed"
    FAVORITES = "favorites"
    COLLECTION = "collection"


class SortBy(str, Enum):
    TITLE = "title"
    ADDED = "added"
    OPENED = "opened"
    PROGRESS = "progress"


class Status(str, Enum):
    ANY = "any"
    UNREAD = "unread"
    READING = "reading"
    COMPLETED = "completed"


@dataclass(frozen=True, slots=True)
class Collection:
    id: int
    name: str
    comic_count: int = 0


@dataclass(frozen=True, slots=True)
class Bookmark:
    id: int
    page: int  # place in the current page order
    label: str = ""


@dataclass(frozen=True, slots=True)
class Progress:
    current_page: int = 0
    last_opened_at: str | None = None
    completed: bool = False
    completion_date: str | None = None


@dataclass(frozen=True, slots=True)
class ComicSummary:
    """Times are ISO 8601 in UTC, so they sort as text."""

    id: int
    title: str
    series: str
    issue_number: str
    page_count: int
    source_location: str
    favorite: bool
    created_at: str
    progress: Progress
    cover: Page | None
    collections: frozenset[int] = frozenset()

    @property
    def status(self) -> Status:
        if self.progress.completed:
            return Status.COMPLETED
        return Status.READING if self.progress.last_opened_at else Status.UNREAD

    @property
    def fraction(self) -> float:
        if self.progress.completed:
            return 1.0
        if not self.progress.last_opened_at or not self.page_count:
            return 0.0
        return min(1.0, (self.progress.current_page + 1) / self.page_count)


@dataclass(frozen=True, slots=True)
class ShelfItem:
    """A comic, or a whole series under its first book's cover."""

    comic: ComicSummary
    books: tuple[ComicSummary, ...] = ()

    @property
    def title(self) -> str:
        return self.comic.series if self.books else self.comic.title


def series_key(comic: ComicSummary) -> str:
    return " ".join(comic.series.split()).casefold()


def book_order(comic: ComicSummary):
    return (natural_text_key(comic.issue_number), natural_text_key(comic.title), comic.id)


def in_series(comics: Iterable[ComicSummary], key: str) -> list[ComicSummary]:
    return sorted((c for c in comics if key and series_key(c) == key), key=book_order)


def stack(found: Iterable[ComicSummary], everything: Iterable[ComicSummary]) -> list[ShelfItem]:
    """Show each series with several books once, at the place of its first match."""
    series: dict[str, list[ComicSummary]] = {}
    for comic in everything:
        series.setdefault(series_key(comic), []).append(comic)
    shown: set[str] = set()
    items: list[ShelfItem] = []
    for comic in found:
        key = series_key(comic)
        if not key or len(series[key]) < 2:
            items.append(ShelfItem(comic))
        elif key not in shown:
            shown.add(key)
            books = sorted(series[key], key=book_order)
            items.append(ShelfItem(books[0], tuple(books)))
    return items


class Reason(str, Enum):
    CONTINUE = "continue"
    NEXT = "next"  # the book before it in the series is finished
    NEW = "new"
    AGAIN = "again"


@dataclass(frozen=True, slots=True)
class Pick:
    """A book the home page offers, and how many books its series has."""

    comic: ComicSummary
    reason: Reason
    books: int = 0


def picks(everything: Iterable[ComicSummary], limit: int = 9) -> list[Pick]:
    """What to read next: one book per series, the latest read first."""
    everything = sorted(everything, key=lambda c: (c.created_at, c.id), reverse=True)
    found: list[tuple[int, str, Pick]] = []
    for item in stack(everything, everything):
        books = item.books or (item.comic,)
        opened = max(c.progress.last_opened_at or "" for c in books)
        reading = [c for c in books if c.status is Status.READING]
        unread = [c for c in books if c.status is Status.UNREAD]
        if reading:
            rank, comic, reason = 0, max(reading, key=lambda c: c.progress.last_opened_at or ""), Reason.CONTINUE
        elif unread:
            started = len(unread) < len(books)
            rank, comic = (0 if started else 1), unread[0]
            reason = Reason.NEXT if started else Reason.NEW
        else:
            rank, comic, reason = 2, books[0], Reason.AGAIN
        found.append((rank, opened, Pick(comic, reason, len(item.books))))
    found.sort(key=lambda f: f[1], reverse=True)  # stable: newest first among equals
    found.sort(key=lambda f: f[0])
    return [pick for _, _, pick in found[:limit]]


def browse(
    comics: Iterable[ComicSummary],
    category: Category = Category.ALL,
    collection_id: int = 0,
    search: str = "",
    status: Status = Status.ANY,
    sort: SortBy = SortBy.TITLE,
) -> list[ComicSummary]:
    found = list(comics)
    if category is Category.READING:
        found = [c for c in found if c.status is Status.READING]
    elif category is Category.COMPLETED:
        found = [c for c in found if c.status is Status.COMPLETED]
    elif category is Category.FAVORITES:
        found = [c for c in found if c.favorite]
    elif category is Category.COLLECTION:
        found = [c for c in found if collection_id in c.collections]
    elif category is Category.RECENTLY_READ:
        found = [c for c in found if c.progress.last_opened_at]

    found.sort(key=lambda c: (natural_text_key(c.title), c.id))
    if category is Category.RECENTLY_ADDED:
        sort = SortBy.ADDED
    elif category is Category.RECENTLY_READ:
        sort = SortBy.OPENED
    if sort is SortBy.ADDED:
        found.sort(key=lambda c: (c.created_at, c.id), reverse=True)
    elif sort is SortBy.OPENED:
        found.sort(key=lambda c: c.progress.last_opened_at or "", reverse=True)
    elif sort is SortBy.PROGRESS:
        found.sort(key=lambda c: c.fraction, reverse=True)
    if category in (Category.RECENTLY_ADDED, Category.RECENTLY_READ):
        found = found[:RECENT_LIMIT]

    if status is not Status.ANY:
        found = [c for c in found if c.status is status]
    words = search.casefold().split()
    if words:
        found = [c for c in found if all(w in f"{c.title} {c.series}".casefold() for w in words)]
    return found
