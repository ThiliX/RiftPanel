"""Library use cases."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import date, datetime, timezone

from ...domain.books import find_books, join_location, separate, split_location
from ...domain.enums import PageLayout, ReadingDirection
from ...domain.exceptions import DuplicateComicError, LibraryError, SourceUnavailableError
from ...domain.library import Bookmark, Collection, ComicSummary
from ...domain.models import Comic
from ...domain.stats import ReadingStats, reading_stats
from ...domain.sync import Place, ServerBook
from ..ports.comic_repository import ComicRepository
from ..ports.page_source import PageSource


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class LibraryService:
    def __init__(self, repository: ComicRepository, clock: Callable[[], str] = utc_now,
                 today: Callable[[], date] = date.today) -> None:
        self._repository = repository
        self._clock = clock
        self._today = today  # the user's own date, so a streak follows their days, not UTC's

    def summaries(self) -> list[ComicSummary]:
        return self._repository.summaries()

    def get(self, comic_id: int) -> Comic:
        comic = self._repository.get(comic_id)
        if comic is None:
            raise LibraryError("This comic is no longer in your library.")
        return comic

    def find_by_source(self, location: str) -> int | None:
        """Also finds a book from a file that was separated into books."""
        found = self._repository.find_by_source(location)
        if found is not None:
            return found
        start = join_location(location, "x")[:-1].casefold()
        ids = [c.id for c in self._repository.summaries() if c.source_location.casefold().startswith(start)]
        return min(ids, default=None)

    def add(self, comic: Comic) -> int:
        if self.find_by_source(comic.source_location) is not None:
            raise DuplicateComicError("This comic is already in your library.")
        return self._repository.add(comic, self._clock())

    def update(self, comic_id: int, comic: Comic) -> None:
        """Save edits, keeping the reader on the same page if it moved."""
        before = self.get(comic_id)
        progress = self._repository.progress(comic_id)
        self._repository.update(comic_id, comic, self._clock())
        if progress.last_opened_at and before.pages:
            at = min(progress.current_page, len(before.pages) - 1)
            locator = before.pages[at].locator
            places = {page.locator: i for i, page in enumerate(comic.pages)}
            moved = places.get(locator, min(at, len(comic.pages) - 1))
            if moved != progress.current_page:
                self._repository.save_progress(comic_id, replace(progress, current_page=moved))

    def split(self, comic_id: int, series: str = "") -> list[int]:
        """Separate a comic that holds several books. Returns their ids in order."""
        comic = self.get(comic_id)
        books = find_books(comic.all_pages)
        if not books:
            raise LibraryError("This comic is a single book.")
        return self._repository.split(comic_id, separate(comic, books, series), self._clock())

    def remove(self, comic_id: int) -> None:
        """Forget a comic. The user's files are never touched."""
        self._repository.remove(comic_id)

    def set_favorite(self, comic_id: int, favorite: bool) -> None:
        self._repository.set_favorite(comic_id, favorite)

    def check_same_comic(self, comic: Comic, source: PageSource) -> None:
        """Raise unless ``source`` holds every page. Reads files, so call off the UI thread."""
        entries, _ = source.list_entries()
        present = {entry.locator for entry in entries}
        missing = sum(page.locator not in present for page in comic.pages)
        if missing:
            raise SourceUnavailableError(
                f"That doesn't look like the same comic: {missing} of its "
                f"{len(comic.pages)} pages are not there."
            )

    def relink(self, comic_id: int, source: PageSource) -> None:
        """Point a comic at the new place its files moved to, after checking it."""
        _, folder = split_location(self.get(comic_id).source_location)
        location = join_location(split_location(source.location)[0], folder)
        owner = self._repository.find_by_source(location)
        if owner not in (None, comic_id):
            raise DuplicateComicError("Another comic in your library already uses that location.")
        self._repository.relocate(comic_id, location, source.source_type.value, self._clock())

    # -- progress -----------------------------------------------------------
    def open(self, comic_id: int) -> tuple[Comic, int]:
        """Record that a comic was opened; returns it and the page to resume at."""
        comic = self.get(comic_id)
        progress = replace(self._repository.progress(comic_id), last_opened_at=self._clock())
        self._repository.save_progress(comic_id, progress)
        return comic, min(progress.current_page, max(0, len(comic.pages) - 1))

    def save_position(self, comic_id: int, page: int, at_end: bool) -> None:
        old = self._repository.progress(comic_id)
        new = replace(old, current_page=page, last_opened_at=old.last_opened_at or self._clock())
        if at_end and not old.completed:
            new = replace(new, completed=True, completion_date=self._clock())
        if new != old:
            self._repository.save_progress(comic_id, new)

    # -- books on the user's servers --------------------------------------------
    def link_server_book(self, comic_id: int, book: ServerBook) -> None:
        self._repository.link_server_book(comic_id, book)

    def server_book(self, comic_id: int) -> ServerBook | None:
        return self._repository.server_book(comic_id)

    def forget_server(self, server_id: str) -> None:
        self._repository.forget_server(server_id)

    def place(self, comic_id: int) -> tuple[Place, int]:
        """Where the reader is in a comic, and how many pages it has."""
        progress = self._repository.progress(comic_id)
        comic = self.get(comic_id)
        return Place(progress.current_page, progress.completed), len(comic.pages)

    def move_to(self, comic_id: int, place: Place) -> None:
        """Take a place read elsewhere (on the user's server)."""
        old = self._repository.progress(comic_id)
        new = replace(old, current_page=place.page, last_opened_at=old.last_opened_at or self._clock())
        if place.done and not old.completed:
            new = replace(new, completed=True, completion_date=self._clock())
        if new != old:
            self._repository.save_progress(comic_id, new)

    # -- reading stats --------------------------------------------------------
    def today(self) -> date:
        return self._today()

    def record_pages(self, pages: int) -> None:
        if pages > 0:
            self._repository.add_pages_read(self._today().isoformat(), pages)

    def stats(self) -> ReadingStats:
        finished: list[date | None] = []
        for text in self._repository.finish_dates():
            try:
                finished.append(datetime.fromisoformat(text).astimezone().date())
            except ValueError:
                finished.append(None)  # still finished, just not known when
        return reading_stats(self._repository.pages_by_day(), finished, self._today())

    def set_completed(self, comic_id: int, completed: bool) -> None:
        old = self._repository.progress(comic_id)
        self._repository.save_progress(
            comic_id,
            replace(old, completed=completed, completion_date=self._clock() if completed else None),
        )

    def restart(self, comic_id: int) -> None:
        self._repository.save_progress(
            comic_id, replace(self._repository.progress(comic_id), current_page=0)
        )

    def set_layout(self, comic_id: int, layout: PageLayout | None) -> None:
        """``None`` decides from the shape of the pages."""
        self._repository.set_layout(comic_id, layout)

    def set_reading_direction(self, comic_id: int, direction: ReadingDirection | None) -> None:
        """``None`` follows the app's default."""
        self._repository.set_reading_direction(comic_id, direction)

    # -- bookmarks ------------------------------------------------------------
    def bookmarks(self, comic_id: int) -> list[Bookmark]:
        return self._repository.bookmarks(comic_id)

    def toggle_bookmark(self, comic_id: int, pages: Sequence[int]) -> bool:
        """Mark the first of the pages in view, or clear every mark on them."""
        marks = [b for b in self._repository.bookmarks(comic_id) if b.page in pages]
        for mark in marks:
            self._repository.remove_bookmark(mark.id)
        if not marks and pages:
            self._repository.add_bookmark(comic_id, pages[0], self._clock())
        return not marks

    def label_bookmark(self, bookmark_id: int, label: str) -> None:
        self._repository.set_bookmark_label(bookmark_id, " ".join(label.split()))

    def remove_bookmark(self, bookmark_id: int) -> None:
        self._repository.remove_bookmark(bookmark_id)

    # -- collections ----------------------------------------------------------
    def collections(self) -> list[Collection]:
        return self._repository.collections()

    def add_collection(self, name: str) -> int:
        return self._repository.add_collection(self._collection_name(name), self._clock())

    def rename_collection(self, collection_id: int, name: str) -> None:
        self._repository.rename_collection(collection_id, self._collection_name(name, collection_id))

    def remove_collection(self, collection_id: int) -> None:
        self._repository.remove_collection(collection_id)

    def set_membership(self, collection_id: int, comic_id: int, member: bool) -> None:
        self._repository.set_membership(collection_id, comic_id, member)

    def _collection_name(self, name: str, own_id: int | None = None) -> str:
        name = " ".join(name.split())
        if not name:
            raise LibraryError("Give the collection a name.")
        for other in self._repository.collections():
            if other.id != own_id and other.name.casefold() == name.casefold():
                raise LibraryError(f"You already have a collection called {other.name}.")
        return name
