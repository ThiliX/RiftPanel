"""SQLite implementation of the comic repository."""

from __future__ import annotations

import sqlite3
from collections import defaultdict

from ...domain.enums import PageLayout, ReadingDirection, SourceType
from ...domain.exceptions import LibraryError
from ...domain.library import Bookmark, Collection, ComicSummary, Progress
from ...domain.models import Comic, ComicDetails, Page
from ...domain.sync import ServerBook
from .connection import Database


def _page(row: sqlite3.Row) -> Page:
    return Page(
        locator=row["source_locator"],
        width=row["width"],
        height=row["height"],
        file_size=row["file_size"],
        rotation=row["rotation"],
        auto_order=row["auto_order"],
        checksum=row["checksum"],
    )


def _progress(row: sqlite3.Row) -> Progress:
    return Progress(
        current_page=row["current_page_index"] or 0,
        last_opened_at=row["last_opened_at"],
        completed=bool(row["completed"]),
        completion_date=row["completion_date"],
    )


def _layout(value: str | None) -> PageLayout | None:
    try:
        return PageLayout(value) if value else None
    except ValueError:  # written by a newer RiftPanel
        return None


class SqliteComicRepository:
    def __init__(self, database: Database) -> None:
        self._db = database

    # -- comics -----------------------------------------------------------------
    def add(self, comic: Comic, now: str) -> int:
        d = comic.details
        with self._db.transaction() as tx:
            comic_id = tx.execute(
                "INSERT INTO comics (title, series, issue_number, volume, description, source_type,"
                " source_location, order_confirmed, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (d.title, d.series, d.issue_number, d.volume, d.description, comic.source_type.value,
                 comic.source_location, comic.order_confirmed, now, now),
            ).lastrowid
            rows = [(page, order) for order, page in enumerate(comic.pages)]
            rows += [(page, None) for page in comic.excluded]
            tx.executemany(
                "INSERT INTO pages (comic_id, auto_order, page_order, source_locator, width, height,"
                " file_size, rotation, checksum) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(comic_id, p.auto_order, order, p.locator, p.width, p.height, p.file_size,
                  p.rotation, p.checksum) for p, order in rows],
            )
            self._set_cover(tx, comic_id, comic)
        return comic_id

    @staticmethod
    def _set_cover(tx: sqlite3.Connection, comic_id: int, comic: Comic) -> None:
        tx.execute(
            "UPDATE comics SET cover_page_id ="
            " (SELECT id FROM pages WHERE comic_id = ? AND page_order = ?) WHERE id = ?",
            (comic_id, comic.cover_index, comic_id),
        )

    def get(self, comic_id: int) -> Comic | None:
        found = self._db.query("SELECT * FROM comics WHERE id = ?", (comic_id,))
        if not found:
            return None
        row = found[0]
        rows = self._db.query(
            "SELECT * FROM pages WHERE comic_id = ? ORDER BY page_order, auto_order", (comic_id,)
        )
        included = [r for r in rows if r["page_order"] is not None]
        cover = next((i for i, r in enumerate(included) if r["id"] == row["cover_page_id"]), 0)
        return Comic(
            details=ComicDetails(
                row["title"], row["series"], row["issue_number"], row["volume"], row["description"]
            ),
            source_type=SourceType(row["source_type"]),
            source_location=row["source_location"],
            pages=tuple(map(_page, included)),
            excluded=tuple(_page(r) for r in rows if r["page_order"] is None),
            cover_index=cover,
            order_confirmed=bool(row["order_confirmed"]),
            reading_direction=ReadingDirection(row["reading_direction"]) if row["reading_direction"] else None,
            layout=_layout(row["layout"]),
        )

    def find_by_source(self, location: str) -> int | None:
        rows = self._db.query("SELECT id FROM comics WHERE source_location = ?", (location,))
        return rows[0]["id"] if rows else None

    def update(self, comic_id: int, comic: Comic, now: str) -> None:
        d = comic.details
        with self._db.transaction() as tx:
            tx.execute(
                "UPDATE comics SET title = ?, series = ?, issue_number = ?, volume = ?, description = ?,"
                " order_confirmed = ?, updated_at = ? WHERE id = ?",
                (d.title, d.series, d.issue_number, d.volume, d.description,
                 comic.order_confirmed, now, comic_id),
            )
            # Rows are updated in place so page ids stay stable.
            rows = [(page, order) for order, page in enumerate(comic.pages)]
            rows += [(page, None) for page in comic.excluded]
            tx.executemany(
                "UPDATE pages SET page_order = ?, rotation = ? WHERE comic_id = ? AND source_locator = ?",
                [(order, p.rotation, comic_id, p.locator) for p, order in rows],
            )
            self._set_cover(tx, comic_id, comic)

    def relocate(self, comic_id: int, location: str, source_type: str, now: str) -> None:
        with self._db.transaction() as tx:
            tx.execute(
                "UPDATE comics SET source_location = ?, source_type = ?, updated_at = ? WHERE id = ?",
                (location, source_type, now, comic_id),
            )

    def split(self, comic_id: int, books: list[Comic], now: str) -> list[int]:
        old = self.get(comic_id)
        progress = self.progress(comic_id)
        ids: list[int] = []
        at = min(progress.current_page, len(old.pages) - 1) if old and old.pages else 0
        here = old.pages[at].locator if old and old.pages else ""
        current = next((i for i, b in enumerate(books) if any(p.locator == here for p in b.pages)), 0)
        with self._db.transaction() as tx:
            for number, book in enumerate(books):
                d = book.details
                new_id = tx.execute(
                    "INSERT INTO comics (title, series, issue_number, volume, description, source_type,"
                    " source_location, favorite, order_confirmed, created_at, updated_at, reading_direction, layout)"
                    " SELECT ?, ?, ?, ?, ?, source_type, ?, favorite, order_confirmed, created_at, ?,"
                    " reading_direction, layout FROM comics WHERE id = ?",
                    (d.title, d.series, d.issue_number, d.volume, d.description,
                     book.source_location, now, comic_id),
                ).lastrowid
                ids.append(new_id)
                rows = [(p, order) for order, p in enumerate(book.pages)] + [(p, None) for p in book.excluded]
                tx.executemany(
                    "UPDATE pages SET comic_id = ?, page_order = ? WHERE comic_id = ? AND source_locator = ?",
                    [(new_id, order, comic_id, p.locator) for p, order in rows],
                )
                self._set_cover(tx, new_id, book)
                tx.execute(
                    "UPDATE bookmarks SET comic_id = ? WHERE page_id IN (SELECT id FROM pages WHERE comic_id = ?)",
                    (new_id, new_id),
                )
                tx.execute(
                    "INSERT INTO collection_comics (collection_id, comic_id)"
                    " SELECT collection_id, ? FROM collection_comics WHERE comic_id = ?", (new_id, comic_id),
                )
                read = progress.completed or number < current
                if progress.last_opened_at and (read or number == current):
                    place = next((i for i, p in enumerate(book.pages) if p.locator == here), 0)
                    tx.execute(
                        "INSERT INTO reading_progress VALUES (?, ?, ?, ?, ?)",
                        (new_id, place, progress.last_opened_at, read,
                         (progress.completion_date or now) if read else None),
                    )
            left = tx.execute("SELECT COUNT(*) FROM pages WHERE comic_id = ?", (comic_id,)).fetchone()[0]
            if left:  # would be deleted with the old comic
                raise LibraryError("These books could not be separated.")
            tx.execute("DELETE FROM comics WHERE id = ?", (comic_id,))
        return ids

    def remove(self, comic_id: int) -> None:
        with self._db.transaction() as tx:
            tx.execute("DELETE FROM comics WHERE id = ?", (comic_id,))

    def set_favorite(self, comic_id: int, favorite: bool) -> None:
        with self._db.transaction() as tx:
            tx.execute("UPDATE comics SET favorite = ? WHERE id = ?", (favorite, comic_id))

    def summaries(self) -> list[ComicSummary]:
        members: dict[int, set[int]] = defaultdict(set)
        for row in self._db.query("SELECT collection_id, comic_id FROM collection_comics"):
            members[row["comic_id"]].add(row["collection_id"])
        rows = self._db.query(
            """
            SELECT c.id, c.title, c.series, c.issue_number, c.source_location, c.favorite, c.created_at,
                   r.current_page_index, r.last_opened_at, r.completed, r.completion_date,
                   (SELECT COUNT(*) FROM pages n WHERE n.comic_id = c.id AND n.page_order IS NOT NULL)
                       AS page_count,
                   p.id AS page_id, p.source_locator, p.width, p.height, p.file_size, p.rotation,
                   p.auto_order, p.checksum
            FROM comics c
            LEFT JOIN reading_progress r ON r.comic_id = c.id
            LEFT JOIN pages p ON p.id = c.cover_page_id
            """
        )
        return [
            ComicSummary(
                id=row["id"],
                title=row["title"],
                series=row["series"],
                issue_number=row["issue_number"],
                page_count=row["page_count"],
                source_location=row["source_location"],
                favorite=bool(row["favorite"]),
                created_at=row["created_at"],
                progress=_progress(row),
                cover=_page(row) if row["page_id"] is not None else None,
                collections=frozenset(members.get(row["id"], ())),
            )
            for row in rows
        ]

    # -- progress -----------------------------------------------------------------
    def progress(self, comic_id: int) -> Progress:
        rows = self._db.query("SELECT * FROM reading_progress WHERE comic_id = ?", (comic_id,))
        return _progress(rows[0]) if rows else Progress()

    def save_progress(self, comic_id: int, progress: Progress) -> None:
        with self._db.transaction() as tx:
            # SELECT from comics: a comic removed meanwhile is silently ignored.
            tx.execute(
                "INSERT INTO reading_progress (comic_id, current_page_index, last_opened_at, completed,"
                " completion_date) SELECT id, ?, ?, ?, ? FROM comics WHERE id = ?"
                " ON CONFLICT (comic_id) DO UPDATE SET current_page_index = excluded.current_page_index,"
                " last_opened_at = excluded.last_opened_at, completed = excluded.completed,"
                " completion_date = excluded.completion_date",
                (progress.current_page, progress.last_opened_at, progress.completed,
                 progress.completion_date, comic_id),
            )

    # -- books on the user's servers ---------------------------------------------------
    def link_server_book(self, comic_id: int, book: ServerBook) -> None:
        with self._db.transaction() as tx:
            tx.execute(
                "INSERT INTO server_books (comic_id, server_id, kind, book, base) SELECT id, ?, ?, ?, ? FROM comics"
                " WHERE id = ? ON CONFLICT (comic_id) DO UPDATE SET server_id = excluded.server_id,"
                " kind = excluded.kind, book = excluded.book, base = excluded.base",
                (book.server_id, book.kind, book.book, book.base, comic_id),
            )

    def server_book(self, comic_id: int) -> ServerBook | None:
        rows = self._db.query("SELECT * FROM server_books WHERE comic_id = ?", (comic_id,))
        return ServerBook(rows[0]["server_id"], rows[0]["kind"], rows[0]["book"], rows[0]["base"]) if rows else None

    def forget_server(self, server_id: str) -> None:
        with self._db.transaction() as tx:
            tx.execute("DELETE FROM server_books WHERE server_id = ?", (server_id,))

    # -- reading stats ---------------------------------------------------------------
    def add_pages_read(self, day: str, pages: int) -> None:
        with self._db.transaction() as tx:
            tx.execute(
                "INSERT INTO reading_days (day, pages) VALUES (?, ?)"
                " ON CONFLICT (day) DO UPDATE SET pages = pages + excluded.pages",
                (day, pages),
            )

    def pages_by_day(self) -> dict[str, int]:
        return {row["day"]: row["pages"] for row in self._db.query("SELECT day, pages FROM reading_days")}

    def finish_dates(self) -> list[str]:
        rows = self._db.query(
            "SELECT completion_date FROM reading_progress WHERE completed AND completion_date IS NOT NULL"
        )
        return [row["completion_date"] for row in rows]

    def set_layout(self, comic_id: int, layout: PageLayout | None) -> None:
        with self._db.transaction() as tx:
            tx.execute("UPDATE comics SET layout = ? WHERE id = ?", (layout.value if layout else None, comic_id))

    def set_reading_direction(self, comic_id: int, direction: ReadingDirection | None) -> None:
        with self._db.transaction() as tx:
            tx.execute(
                "UPDATE comics SET reading_direction = ? WHERE id = ?",
                (direction.value if direction else None, comic_id),
            )

    # -- bookmarks: tied to the page itself, so they follow it when pages move ------
    def bookmarks(self, comic_id: int) -> list[Bookmark]:
        rows = self._db.query(
            "SELECT b.id, p.page_order, b.label FROM bookmarks b JOIN pages p ON p.id = b.page_id"
            " WHERE b.comic_id = ? AND p.page_order IS NOT NULL ORDER BY p.page_order",
            (comic_id,),
        )
        return [Bookmark(row["id"], row["page_order"], row["label"]) for row in rows]

    def add_bookmark(self, comic_id: int, page: int, now: str) -> None:
        with self._db.transaction() as tx:
            tx.execute(
                "INSERT OR IGNORE INTO bookmarks (comic_id, page_id, created_at)"
                " SELECT comic_id, id, ? FROM pages WHERE comic_id = ? AND page_order = ?",
                (now, comic_id, page),
            )

    def set_bookmark_label(self, bookmark_id: int, label: str) -> None:
        with self._db.transaction() as tx:
            tx.execute("UPDATE bookmarks SET label = ? WHERE id = ?", (label, bookmark_id))

    def remove_bookmark(self, bookmark_id: int) -> None:
        with self._db.transaction() as tx:
            tx.execute("DELETE FROM bookmarks WHERE id = ?", (bookmark_id,))

    # -- collections ---------------------------------------------------------------
    def collections(self) -> list[Collection]:
        rows = self._db.query(
            "SELECT c.id, c.name, COUNT(m.comic_id) AS total FROM collections c"
            " LEFT JOIN collection_comics m ON m.collection_id = c.id"
            " GROUP BY c.id ORDER BY c.name COLLATE NOCASE"
        )
        return [Collection(row["id"], row["name"], row["total"]) for row in rows]

    def add_collection(self, name: str, now: str) -> int:
        with self._db.transaction() as tx:
            return tx.execute(
                "INSERT INTO collections (name, created_at) VALUES (?, ?)", (name, now)
            ).lastrowid

    def rename_collection(self, collection_id: int, name: str) -> None:
        with self._db.transaction() as tx:
            tx.execute("UPDATE collections SET name = ? WHERE id = ?", (name, collection_id))

    def remove_collection(self, collection_id: int) -> None:
        with self._db.transaction() as tx:
            tx.execute("DELETE FROM collections WHERE id = ?", (collection_id,))

    def set_membership(self, collection_id: int, comic_id: int, member: bool) -> None:
        with self._db.transaction() as tx:
            if member:
                tx.execute(
                    "INSERT OR IGNORE INTO collection_comics (collection_id, comic_id) VALUES (?, ?)",
                    (collection_id, comic_id),
                )
            else:
                tx.execute(
                    "DELETE FROM collection_comics WHERE collection_id = ? AND comic_id = ?",
                    (collection_id, comic_id),
                )
