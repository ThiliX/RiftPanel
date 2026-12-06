import zipfile

import pytest
from conftest import image_bytes

from riftpanel.core.application.services.import_service import ImportService
from riftpanel.core.domain import exceptions as ex
from riftpanel.core.infrastructure.cache.thumbnail_cache import ThumbnailDiskCache
from riftpanel.core.infrastructure.imaging.page_loader import PageLoader
from riftpanel.core.infrastructure.imaging.processor import PillowImageProcessor
from riftpanel.core.infrastructure.sources.factory import open_source
from riftpanel.core.infrastructure.sources.limits import SourceLimits

IMG = image_bytes()


def scan(path, limits=None, **kw):
    source = open_source(path, limits)
    try:
        return ImportService(PillowImageProcessor()).scan(source, **kw)
    finally:
        source.close()


def names(proposal):
    return [p.locator for p in proposal.comic.pages]


def test_folder(comic_folder):
    before = {p: p.read_bytes() for p in comic_folder.iterdir()}
    progress = []
    result = scan(comic_folder, on_progress=lambda *a: progress.append(a))
    assert names(result) == [f"page{n}.png" for n in (1, 2, 3, 10, 11)]
    assert result.comic.title == "My Comic" and progress[-1] == (5, 5)
    assert (result.comic.pages[0].width, result.comic.pages[0].height) == (60, 90)
    assert {p: p.read_bytes() for p in comic_folder.iterdir()} == before


@pytest.mark.parametrize("name", ["a.cbz", "a.zip", "A.CBZ"])
def test_archives(make_zip, name):
    path = make_zip([("b/10.png", IMG), ("b/2.png", IMG), ("x.txt", b"hi"), ("__MACOSX/b/._2.png", b"")], name)
    result = scan(path)
    assert names(result) == ["b/2.png", "b/10.png"] and not result.skipped


def test_empty_and_unsupported(tmp_path, make_zip):
    (tmp_path / "empty").mkdir()
    (tmp_path / "x.pdf").write_bytes(b"%PDF")
    for path, error in [
        (tmp_path / "empty", ex.EmptyComicError),
        (make_zip([("a.txt", b"")]), ex.EmptyComicError),
        (tmp_path / "x.pdf", ex.UnsupportedSourceError),
        (tmp_path / "gone.cbz", ex.SourceUnavailableError),
    ]:
        with pytest.raises(error):
            scan(path)


def test_invalid_image_is_skipped(comic_folder):
    (comic_folder / "page4.png").write_bytes(b"broken")
    result = scan(comic_folder)
    assert len(result.comic.pages) == 5 and result.skipped[0].locator == "page4.png"


def test_corrupt_archive(tmp_path, make_zip):
    bad = tmp_path / "bad.cbz"
    bad.write_bytes(b"PK\x03\x04 nonsense")
    with pytest.raises(ex.CorruptArchiveError):
        scan(bad)
    # Damage one stored member: the other page must survive.
    path = make_zip([("1.png", IMG), ("2.png", IMG)], "half.cbz")
    raw = bytearray(path.read_bytes())
    raw[raw.index(IMG) + len(IMG) // 2] ^= 0xFF
    path.write_bytes(raw)
    result = scan(path)
    assert names(result) == ["2.png"] and len(result.skipped) == 1


@pytest.mark.filterwarnings("ignore:Duplicate name")
def test_duplicate_entries(make_zip):
    result = scan(make_zip([("1.png", IMG), ("1.png", IMG)]))
    assert names(result) == ["1.png"] and "twice" in result.skipped[0].reason


def test_path_traversal_is_refused(make_zip):
    bad = ["../evil.png", "/abs.png", "C:/evil.png", "a/../../b.png", "..\\win.png"]
    members = []
    for name in bad:
        info = zipfile.ZipInfo("placeholder")
        info.filename = name  # bypass zipfile's own clean-up
        members.append((info, IMG))
    result = scan(make_zip([("1.png", IMG), *members]))
    assert names(result) == ["1.png"] and len(result.skipped) == len(bad)


def test_archive_limits(make_zip):
    two = make_zip([("1.png", IMG), ("2.png", IMG)])
    with pytest.raises(ex.UnsafeArchiveError):
        scan(two, SourceLimits(max_entries=1))
    with pytest.raises(ex.UnsafeArchiveError):
        scan(two, SourceLimits(max_total_bytes=len(IMG) + 1))
    with pytest.raises(ex.EmptyComicError):
        scan(two, SourceLimits(max_file_bytes=10))
    bomb = make_zip([("1.png", IMG), ("b.png", b"\0" * 5_000_000)], "bomb.zip", zipfile.ZIP_DEFLATED)
    assert "suspicious" in scan(bomb).skipped[0].reason


def test_cancel(comic_folder):
    with pytest.raises(ex.ImportCancelledError):
        scan(comic_folder, is_cancelled=lambda: True)


def test_loader_reads_archive_and_survives_missing_files(make_zip, comic_folder, tmp_path):
    loader = PageLoader(PillowImageProcessor(), ThumbnailDiskCache(tmp_path / "t"), 10_000_000)
    for path in (make_zip([("1.png", IMG)]), comic_folder):
        source = open_source(path)
        comic = ImportService(PillowImageProcessor()).scan(source).comic
        session = loader.open(comic, source)
        assert loader.page(session, 0, 0, 45).height == 45
        assert loader.thumbnail(session, 0).width == 60
        loader.preload(session, [0, 99], 0, 45)
        if path.is_dir():
            (path / "page2.png").unlink()
            with pytest.raises(ex.SourceUnavailableError):
                loader.page(session, 1)
        loader.close(session)
        with pytest.raises(ex.SourceUnavailableError):
            loader.page(session, 0)
    loader.shutdown()


def test_folder_source_cannot_escape_root(comic_folder):
    (comic_folder.parent / "secret.png").write_bytes(IMG)
    with pytest.raises(ex.SourceUnavailableError):
        open_source(comic_folder).read("../secret.png")


def test_core_does_not_depend_on_qt():
    import pathlib

    import riftpanel.core

    root = pathlib.Path(riftpanel.core.__file__).parent
    assert not [f for f in root.rglob("*.py") if "PySide6" in f.read_text("utf-8")]


def test_loader_cuts_tall_pages_into_slices(make_zip, tmp_path):
    from riftpanel.core.domain.webtoon import SLICE

    tall = image_bytes("PNG", size=(100, SLICE * 2 + 50), color=(200, 40, 40))
    loader = PageLoader(PillowImageProcessor(), ThumbnailDiskCache(tmp_path / "t"), 50_000_000)
    source = open_source(make_zip([("1.png", tall)]))
    comic = ImportService(PillowImageProcessor()).scan(source).comic
    session = loader.open(comic, source)
    parts = [loader.strip(session, 0, 100, part) for part in range(3)]
    assert [p.height for p in parts] == [SLICE, SLICE, 50] and all(p.width == 100 for p in parts)
    assert parts[2].rgba[:4] == bytes((200, 40, 40, 255))
    with pytest.raises(ex.RiftPanelError):
        loader.strip(session, 0, 100, 3)
    loader.close(session)
    loader.shutdown()
