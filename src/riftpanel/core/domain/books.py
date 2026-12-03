"""Finds separate books kept together in one folder or archive."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace

from .metadata import clean_name, suggest_details
from .models import Comic, ComicDetails, Page
from .ordering import natural_key

_FEWEST_PAGES = 8  # smaller folders belong to the book before them
_SEPARATOR = "|"  # never part of a Windows path
# Folders inside one book, rather than books of their own.
_INSIDE = re.compile(
    r"^(?:covers?|variants?|extras?|bonus|ads?|art|scans?|pages?|images?)\b|\b(?:chapter|chap|ch|part|pt|act|scene)\W{0,2}\d",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class Book:
    folder: str  # inside the source
    locators: frozenset[str]

    @property
    def name(self) -> str:
        return self.folder.rsplit("/", 1)[-1]


def split_location(location: str) -> tuple[str, str]:
    """A book's file on disk, and its folder inside that file ("" for all of it)."""
    path, _, folder = location.partition(_SEPARATOR)
    return path, folder


def join_location(path: str, folder: str) -> str:
    return f"{path}{_SEPARATOR}{folder}" if folder else path


def find_books(pages: Sequence[Page]) -> list[Book]:
    """Two or more books, in reading order, or nothing."""
    ordered = sorted(pages, key=lambda page: natural_key(page.locator))
    books = _split([p.locator for p in ordered], "")
    return books if len(books) > 1 else []


def _split(locators: list[str], folder: str) -> list[Book]:
    start = len(folder) + 1 if folder else 0
    children: dict[str, list[str]] = {}
    loose: list[str] = []
    for locator in locators:
        name, slash, _ = locator[start:].partition("/")
        if slash:
            children.setdefault(name, []).append(locator)
        else:
            loose.append(locator)
    whole = [Book(folder, frozenset(locators))]
    prefix = folder + "/" if folder else ""
    if len(children) == 1 and not loose:
        name, inside = next(iter(children.items()))
        return _split(inside, prefix + name)
    likely = [n for n, found in children.items() if len(found) >= _FEWEST_PAGES and not _INSIDE.search(n)]
    if len(likely) < 2 or len(loose) >= _FEWEST_PAGES:
        return whole
    books: list[Book] = []
    strays = list(loose)
    for name, found in children.items():
        if name in likely:
            books += _split(found, prefix + name)
        elif books:
            books[-1] = replace(books[-1], locators=books[-1].locators | set(found))
        else:
            strays += found
    books[0] = replace(books[0], locators=books[0].locators | set(strays))
    return books


def separate(comic: Comic, books: Sequence[Book], series: str = "") -> list[Comic]:
    """One comic for each book, keeping the order, left-out pages and cover."""
    path, _ = split_location(comic.source_location)
    guesses = [suggest_details(book.name) for book in books]
    shared = {guess.series for guess in guesses}
    series = series or comic.details.series or (shared.pop() if len(shared) == 1 else "") or comic.title
    cover = comic.pages[comic.cover_index].locator if comic.pages else ""
    found = []
    for book, guess in zip(books, guesses):
        pages = tuple(p for p in comic.pages if p.locator in book.locators)
        excluded = tuple(p for p in comic.excluded if p.locator in book.locators)
        if not pages:  # everything was left out, so keep it in sight
            pages, excluded = excluded, ()
        issue = guess.issue_number or (m.group(1) if (m := re.search(r"(\d+)\W*$", clean_name(book.name))) else "")
        if guess.series or not clean_name(book.name).strip("0123456789 #"):
            title = " ".join(filter(None, (guess.series or series, issue)))
        else:
            title = clean_name(book.name)
        at = next((i for i, p in enumerate(pages) if p.locator == cover), 0)
        details = ComicDetails(title, series, issue, guess.volume, "")
        found.append(
            replace(comic, details=details, source_location=join_location(path, book.folder),
                    pages=pages, excluded=excluded, cover_index=at)
        )
    return found
