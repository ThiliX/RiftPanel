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
