import pytest

from riftpanel.core.domain.library import (
    Category, ComicSummary, Progress, Reason, SortBy, Status, browse, picks, stack,
)


def comic(id, title, series="", opened=None, page=0, done=False, fav=False, cols=()):
    return ComicSummary(id, title, series, "", 10, f"/{id}", fav, f"2026-01-0{id}",
                        Progress(page, opened, done), None, frozenset(cols))


SHELF = [
    comic(1, "Rift 10", "Saga", opened="2026-02-01", page=4),
    comic(2, "rift 2", opened="2026-02-03", done=True, fav=True),
    comic(3, "Áurora", cols=[7]),
    comic(4, "Zed", opened="2026-02-02", page=8, cols=[7, 8]),
]


def ids(**kw):
    return [c.id for c in browse(SHELF, **kw)]


@pytest.mark.parametrize(
    "kw, expected",
    [
        ({}, [2, 1, 4, 3]),
        ({"category": Category.RECENTLY_ADDED}, [4, 3, 2, 1]),
        ({"category": Category.RECENTLY_READ, "sort": SortBy.TITLE}, [2, 4, 1]),
        ({"category": Category.READING}, [1, 4]),
        ({"category": Category.COMPLETED}, [2]),
        ({"category": Category.FAVORITES}, [2]),
        ({"category": Category.COLLECTION, "collection_id": 7}, [4, 3]),
        ({"sort": SortBy.PROGRESS}, [2, 4, 1, 3]),
        ({"sort": SortBy.OPENED}, [2, 4, 1, 3]),
        ({"sort": SortBy.ADDED}, [4, 3, 2, 1]),
        ({"status": Status.UNREAD}, [3]),
        ({"search": "RIFT"}, [2, 1]),
        ({"search": "saga 10"}, [1]),
        ({"search": "áUR"}, [3]),
        ({"search": "nothing"}, []),
    ],
)
def test_browse(kw, expected):
    assert ids(**kw) == expected


def test_recent_list_is_limited():
    many = [comic(1, str(n)) for n in range(50)]
    assert len(browse(many, Category.RECENTLY_ADDED)) == 30


def test_progress_fraction():
    assert [c.fraction for c in SHELF] == [0.5, 1.0, 0.0, 0.9]


def test_home_offers_one_book_per_series():
    shelf = [
        comic(1, "Bat 1", "Bat", opened="2026-02-01", done=True), comic(2, "Bat 2", "Bat"), comic(3, "Bat 3", "bat"),
        comic(4, "Solo", opened="2026-02-05", page=3), comic(5, "Fresh"), comic(6, "Old", opened="2026-03-01", done=True),
    ]
    found = [(p.comic.id, p.reason, p.books) for p in picks(shelf)]
    assert found == [(4, Reason.CONTINUE, 0), (2, Reason.NEXT, 3), (5, Reason.NEW, 0), (6, Reason.AGAIN, 0)]
    assert [(i.comic.id, len(i.books)) for i in stack(shelf, shelf)] == [(1, 3), (4, 0), (5, 0), (6, 0)]
