"""Finds and remembers who made each comic."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Sequence

from ...domain.credits import Credits, combine, from_comic_info, read_lines
from ...domain.models import Comic, Page
from ..ports.page_source import PageSource

ReadText = Callable[[PageSource, Sequence[Page]], list[list[str]]]

_FIRST, _LAST = 6, 2   # where credits usually are, in each part of a collection
_LIKELY_LIMIT, _REST_LIMIT = 80, 120


def likely_pages(comic: Comic) -> tuple[list[Page], list[Page]]:
    """Pages worth reading first, then the others."""
    folders: dict[str, list[Page]] = defaultdict(list)
    for page in comic.all_pages:
        folders[page.locator.rpartition("/")[0]].append(page)
    likely: list[Page] = []
    for pages in folders.values():
        likely += pages[:_FIRST] + pages[_FIRST:][-_LAST:]
    likely = likely[:_LIKELY_LIMIT]
    chosen = {page.locator for page in likely}
    return likely, [page for page in comic.all_pages if page.locator not in chosen][:_REST_LIMIT]


def find_credits(comic: Comic, source: PageSource, read_text: ReadText) -> Credits:
    info = source.read_info()
    if info and (credits := from_comic_info(info)):
        return credits
    for pages in likely_pages(comic):
        if pages:
            found = [read_lines(lines) for lines in read_text(source, pages)]
            if credits := combine([page for page in found if page]):
                return credits
    return ()
