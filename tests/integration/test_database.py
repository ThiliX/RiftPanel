import sqlite3
from dataclasses import replace

import pytest

from riftpanel.core.application.services.import_service import ImportService
from riftpanel.core.application.services.library_service import LibraryService
from riftpanel.core.domain import exceptions as ex
from riftpanel.core.domain.arrangement import PageArrangement
from riftpanel.core.domain.enums import ReadingDirection, SourceType
from riftpanel.core.domain.library import Status
from riftpanel.core.domain.models import Comic, ComicDetails, Page
from riftpanel.core.infrastructure.database.connection import Database
from riftpanel.core.infrastructure.database.schema import MIGRATIONS
from riftpanel.core.infrastructure.database.sqlite_repository import SqliteComicRepository
from riftpanel.core.infrastructure.settings.app_settings import DEFAULTS, AppSettings
from riftpanel.core.infrastructure.sources.factory import open_source


def make(title="Comic", where="C:/a", pages=5):
    return Comic(
        ComicDetails(title, "Series", "3", "1", "About"), SourceType.FOLDER, where,
        tuple(Page(f"{n}.png", 60, 90, 10, auto_order=n, checksum=str(n)) for n in range(pages)),
    )


class Clock:
    now = 0

    def __call__(self):
        Clock.now += 1
        return f"2026-01-01T00:00:{Clock.now:06d}"


@pytest.fixture
def path(tmp_path):
    return tmp_path / "library.db"


@pytest.fixture
def library(path):
    db = Database(path)
    yield LibraryService(SqliteComicRepository(db), Clock())
    db.close()


def reopen(path):
    return LibraryService(SqliteComicRepository(Database(path)), Clock())


def edited(comic):
    a = PageArrangement.of(comic)
    a.move(0, 3)      # 1 2 3 0 4
    a.remove(4)       # 1 2 3 0
    a.rotate(1)
    a.set_cover(2)
    return ImportService.confirm(comic, a, comic.details)


def test_manual_arrangement_survives_reopening(library, path):
    comic = edited(make())
    id_ = library.add(comic)
    again = reopen(path).get(id_)
    assert again == comic and again.order_confirmed
    assert [p.locator for p in again.pages] == ["1.png", "2.png", "3.png", "0.png"]
    assert [p.locator for p in again.excluded] == ["4.png"]
    assert again.pages[1].rotation == 90 and again.cover_index == 2
    # Editing continues from the saved order, and reset brings every page back.
    a = PageArrangement.of(again)
    assert not a.is_changed and a.pages() == comic.pages
    a.reset_order()
    assert len(a.items) == 5 and a.is_automatic_order
    a.undo()
    assert a.pages() == comic.pages


def test_duplicate_source_is_refused(library):
    id_ = library.add(make())
    with pytest.raises(ex.DuplicateComicError):
        library.add(make(where="c:/A"))
    assert library.find_by_source("C:/A") == id_ and len(library.summaries()) == 1


def test_failed_import_leaves_nothing_behind(library):
    broken = make()
    broken = Comic(broken.details, broken.source_type, broken.source_location, broken.pages + broken.pages[:1])
    with pytest.raises(ex.LibraryError):
        library.add(broken)
    assert library.summaries() == []
    library.add(make())


def test_remove_deletes_everything_related(library, path):
    id_ = library.add(make())
    library.open(id_)
    library.set_membership(library.add_collection("Mine"), id_, True)
    library.remove(id_)
    with sqlite3.connect(path) as raw:
        for table in ("comics", "pages", "reading_progress", "collection_comics"):
            assert raw.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0
    with pytest.raises(ex.LibraryError):
        library.get(id_)
    library.save_position(id_, 2, False)  # late save for a removed comic


def test_progress_round_trip_and_completion(library, path):
    id_ = library.add(make())
    assert library.summaries()[0].status is Status.UNREAD
    assert library.open(id_)[1] == 0
    library.save_position(id_, 2, False)
    fresh = reopen(path)
    assert fresh.open(id_)[1] == 2 and fresh.summaries()[0].status is Status.READING
    library.save_position(id_, 4, True)
    done = library.summaries()[0]
    assert done.status is Status.COMPLETED and done.progress.completion_date
    library.save_position(id_, 1, False)
    assert library.summaries()[0].status is Status.COMPLETED
    library.set_completed(id_, False)
    assert library.summaries()[0].progress.completion_date is None
    library.restart(id_)
    assert library.open(id_)[1] == 0


def test_editing_keeps_the_reader_on_the_same_page(library):
    id_ = library.add(make())
    library.open(id_)
    library.save_position(id_, 1, False)
    library.update(id_, edited(library.get(id_)))
    assert library.open(id_)[1] == 0  # page "1.png" is now first
    library.save_position(id_, 3, False)
    a = PageArrangement.of(library.get(id_))
    a.remove(3)
    library.update(id_, ImportService.confirm(library.get(id_), a, ComicDetails("New")))
    comic, page = library.open(id_)
    assert page == 2 and comic.title == "New"


def test_favorites_and_collections(library):
    one, two = library.add(make("A", "a")), library.add(make("B", "b"))
    library.set_favorite(two, True)
    col = library.add_collection("  Best   ones ")
    library.set_membership(col, one, True)
    library.set_membership(col, one, True)
    assert library.collections()[0].name == "Best ones" and library.collections()[0].comic_count == 1
    by_id = {s.id: s for s in library.summaries()}
    assert by_id[two].favorite and by_id[one].collections == {col}
    for bad in ("", "  ", "best ONES"):
        with pytest.raises(ex.LibraryError):
            library.add_collection(bad)
    library.rename_collection(col, "BEST ones")
    library.remove_collection(col)
    assert library.collections() == [] and len(library.summaries()) == 2


def test_relink(library, comic_folder, tmp_path):
    from riftpanel.core.infrastructure.imaging.processor import PillowImageProcessor

    source = open_source(comic_folder)
    id_ = library.add(ImportService(PillowImageProcessor()).scan(source).comic)
    library.open(id_)
    library.save_position(id_, 3, False)
    moved = comic_folder.rename(tmp_path / "moved")
    library.check_same_comic(library.get(id_), open_source(moved))
    library.relink(id_, open_source(moved))
    assert library.get(id_).source_location == str(moved.resolve()) and library.open(id_)[1] == 3
    (moved / "page3.png").unlink()
    with pytest.raises(ex.SourceUnavailableError, match="1 of its 5"):
        library.check_same_comic(library.get(id_), open_source(moved))
    library.add(make(where=str(tmp_path.resolve())))
    with pytest.raises(ex.DuplicateComicError):
        library.relink(id_, open_source(tmp_path))


def test_hostile_text_is_stored_as_text(library):
    nasty = "'); DROP TABLE comics; --"
    id_ = library.add(make(nasty, nasty))
    library.add_collection(nasty)
    assert library.get(id_).title == nasty


# -- migrations -----------------------------------------------------------------
def test_upgrade_keeps_data_and_makes_a_backup(path):
    db = Database(path)
    LibraryService(SqliteComicRepository(db)).add(make())
    db.close()
    newer = Database(path, (*MIGRATIONS, "ALTER TABLE comics ADD COLUMN extra TEXT"))
    assert newer.version == len(MIGRATIONS) + 1
    assert newer.query("SELECT title, extra FROM comics")[0]["title"] == "Comic"
    newer.close()
    assert path.with_suffix(f".v{len(MIGRATIONS)}.bak").exists()
    with pytest.raises(ex.LibraryError, match="newer version"):
        Database(path)


def test_failed_upgrade_changes_nothing(path):
    Database(path).close()
    with pytest.raises(ex.LibraryError):
        Database(path, (*MIGRATIONS, "CREATE TABLE half (id INTEGER); CREATE TABLE comics (id INTEGER)"))
    db = Database(path)
    assert db.version == len(MIGRATIONS)
    assert not db.query("SELECT 1 FROM sqlite_master WHERE name = 'half'")


def test_damaged_file_is_reported_and_left_alone(path):
    path.write_bytes(b"this is not a database" * 100)
    before = path.read_bytes()
    with pytest.raises(ex.LibraryError):
        Database(path)
    assert path.read_bytes() == before


# -- settings -----------------------------------------------------------------------
def test_settings_round_trip_and_old_file(path, tmp_path):
    old = tmp_path / "settings.json"
    old.write_text('{"reading_direction": "rtl", "page_mode": "sideways", "animation_ms": "x"}')
    db = Database(path)
    settings = AppSettings(db, old)
    assert settings.get("reading_direction") == "rtl"
    assert settings.get("page_mode") == DEFAULTS["page_mode"]
    assert settings.set("sound_volume", 9) and not settings.set("sound_volume", 1.0)
    settings.save()
    old.write_text('{"reading_direction": "ltr"}')
    again = AppSettings(db, old)
    assert again.get("reading_direction") == "rtl" and again.get("sound_volume") == 1.0
    old.write_text("{broken")
    assert AppSettings(Database(None), old).get("animation_ms") == DEFAULTS["animation_ms"]


# -- bookmarks and direction -----------------------------------------------------------
def test_bookmarks_follow_their_page(library):
    id_ = library.add(make())
    assert library.toggle_bookmark(id_, [1, 2])
    mark = library.bookmarks(id_)[0]
    assert (mark.page, mark.label) == (1, "")
    library.label_bookmark(mark.id, " a  note ")
    comic = library.get(id_)
    pages = comic.pages
    library.update(id_, replace(comic, pages=(*pages[2:], pages[1], pages[0])))
    assert [(b.page, b.label) for b in library.bookmarks(id_)] == [(len(pages) - 2, "a note")]
    # Left out: hidden, then back when the page returns.
    library.update(id_, replace(comic, pages=(pages[0], *pages[2:]), excluded=(pages[1],)))
    assert library.bookmarks(id_) == []
    library.update(id_, comic)
    assert library.bookmarks(id_)[0].page == 1
    assert not library.toggle_bookmark(id_, [1, 2])
    assert library.bookmarks(id_) == []


def test_removing_a_comic_removes_its_bookmarks(library):
    id_ = library.add(make())
    library.toggle_bookmark(id_, [0])
    library.remove(id_)
    assert library.bookmarks(id_) == []


def test_reading_direction_is_kept_when_editing(library):
    id_ = library.add(make())
    assert library.get(id_).reading_direction is None
    library.set_reading_direction(id_, ReadingDirection.RIGHT_TO_LEFT)
    library.update(id_, make(title="Edited"))
    assert library.get(id_).reading_direction is ReadingDirection.RIGHT_TO_LEFT
    library.set_reading_direction(id_, None)
    assert library.get(id_).reading_direction is None


def test_version_1_library_upgrades(path):
    old = Database(path, MIGRATIONS[:1])
    old.close()
    db = Database(path)
    library = LibraryService(SqliteComicRepository(db))
    id_ = library.add(make())
    library.toggle_bookmark(id_, [0])
    assert library.bookmarks(id_) and path.with_suffix(".v1.bak").exists()
    db.close()


def test_reading_stats_are_kept(path):
    from datetime import date

    days = iter([date(2026, 3, 1), date(2026, 3, 1), date(2026, 3, 2), date(2026, 3, 2)])
    db = Database(path)
    library = LibraryService(SqliteComicRepository(db), Clock(), lambda: next(days, date(2026, 3, 2)))
    library.record_pages(5)
    library.record_pages(3)  # the same day adds up
    library.record_pages(0)  # nothing to record
    library.record_pages(4)
    id_ = library.add(make())
    library.save_position(id_, 4, at_end=True)
    db.close()

    db = Database(path)
    again = LibraryService(SqliteComicRepository(db), Clock(), lambda: date(2026, 3, 2))
    stats = again.stats()
    assert stats.week[-2:] == (8, 4) and stats.streak == 2 and stats.finished == 1
    again.remove(id_)
    assert again.stats().finished == 0 and again.stats().pages_week == 12  # pages read stay read
    db.close()


def test_version_2_library_upgrades_to_reading_stats(path):
    old = Database(path, MIGRATIONS[:2])
    old.close()
    db = Database(path)
    LibraryService(SqliteComicRepository(db)).record_pages(2)
    assert db.version == len(MIGRATIONS) and path.with_suffix(".v2.bak").exists()
    db.close()


def test_read_as_is_kept_and_follows_split_books(library, path):
    from riftpanel.core.domain.enums import PageLayout

    id_ = library.add(make())
    assert library.get(id_).layout is None
    library.set_layout(id_, PageLayout.WEBTOON)
    assert reopen(path).get(id_).layout is PageLayout.WEBTOON
    library.set_layout(id_, None)
    assert library.get(id_).layout is None


def test_version_3_library_upgrades_to_read_as(path):
    from riftpanel.core.domain.enums import PageLayout

    old = Database(path, MIGRATIONS[:3])
    LibraryService(SqliteComicRepository(old)).add(make())
    old.close()
    db = Database(path)
    library = LibraryService(SqliteComicRepository(db))
    id_ = library.summaries()[0].id
    assert library.get(id_).layout is None
    library.set_layout(id_, PageLayout.BOOK)
    assert library.get(id_).layout is PageLayout.BOOK and path.with_suffix(".v3.bak").exists()
    db.close()


def test_server_links_are_kept_and_go_with_their_comic(library, path):
    from riftpanel.core.domain.sync import Place, ServerBook

    a, b = library.add(make("A", "C:/a")), library.add(make("B", "C:/b"))
    book = ServerBook("srv1", "komga", "0B1", "https://nas/komga")
    library.link_server_book(a, book)
    library.link_server_book(b, ServerBook("srv2", "kavita", "1/2/3", "http://nas:5000"))
    assert reopen(path).server_book(a) == book
    library.remove(a)
    assert library.server_book(a) is None
    library.forget_server("srv2")  # the user removed that server: its comics stay
    assert library.server_book(b) is None and library.get(b)

    library.move_to(b, Place(3, False))
    assert library.place(b) == (Place(3, False), 5)
    library.move_to(b, Place(4, True))
    place, _ = library.place(b)
    assert place == Place(4, True)


def test_version_4_library_upgrades_to_server_links(path):
    from riftpanel.core.domain.sync import ServerBook

    old = Database(path, MIGRATIONS[:4])
    LibraryService(SqliteComicRepository(old)).add(make())
    old.close()
    db = Database(path)
    library = LibraryService(SqliteComicRepository(db))
    id_ = library.summaries()[0].id
    library.link_server_book(id_, ServerBook("s", "komga", "X", "https://nas"))
    assert library.server_book(id_).book == "X" and path.with_suffix(".v4.bak").exists()
    db.close()
