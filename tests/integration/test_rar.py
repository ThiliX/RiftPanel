"""CBR and RAR comics, read with the tar.exe that comes with Windows."""

import pytest
from conftest import image_bytes
from rar5 import make_rar5

from riftpanel.core.application.services.import_service import ImportService
from riftpanel.core.domain.exceptions import CorruptArchiveError, UnsafeArchiveError
from riftpanel.core.infrastructure.imaging.processor import PillowImageProcessor
from riftpanel.core.infrastructure.sources import rar_source
from riftpanel.core.infrastructure.sources.factory import open_source
from riftpanel.core.infrastructure.sources.limits import SourceLimits
from riftpanel.core.infrastructure.sources.rar_source import RarPageSource, cache_root, parse_listing, tar_program

def _reads_rar() -> bool:
    """Windows' tar.exe, new enough to read RAR5 (older Windows builds come with an older one)."""
    import subprocess
    import tempfile
    from pathlib import Path

    tar = tar_program()
    if tar is None:
        return False
    with tempfile.TemporaryDirectory() as folder:
        probe = make_rar5(Path(folder) / "probe.rar", [("p.png", b"x")])
        result = subprocess.run([str(tar), "-tf", str(probe)], capture_output=True, check=False)
    return result.returncode == 0 and b"p.png" in result.stdout


pytestmark = pytest.mark.skipif(not _reads_rar(), reason="Needs a tar.exe that reads RAR5, as on Windows 11")

PAGES = [(f"Hero 1/{n:02}.png", image_bytes(color=(n * 40, 20, 90))) for n in (2, 1, 3)]


def test_a_cbr_opens_like_a_cbz(tmp_path):
    path = make_rar5(tmp_path / "Hero 1.cbr", [*PAGES, ("Hero 1/notes.txt", b"not a page"),
                                               ("ComicInfo.xml", b"<ComicInfo><Title>Hero One</Title><Writer>Ann</Writer></ComicInfo>")])
    source = open_source(path)
    assert isinstance(source, RarPageSource)
    try:
        comic = ImportService(PillowImageProcessor()).scan(source).comic
        assert [p.locator for p in comic.pages] == ["Hero 1/01.png", "Hero 1/02.png", "Hero 1/03.png"]
        assert source.read("Hero 1/02.png") == PAGES[0][1]
        assert b"Hero One" in source.read_info()
    finally:
        source.close()
    assert len([p for p in cache_root().iterdir() if p.is_dir()]) == 1  # unpacked once, kept for next time


def test_names_with_spaces_and_odd_entries():
    listing = parse_listing(
        "-rw-r--r--  0 0      0          50 Jan 01  1970 Hero/p 1.jpg\n"
        "drwxr-xr-x  0 0      0           0 Jan 01  1970 Hero\n"
        "garbage line\n"
    )
    assert listing == [("Hero/p 1.jpg", 50)]


def test_unsafe_and_oversized_pages_are_skipped(tmp_path):
    path = make_rar5(tmp_path / "x.cbr", [("../evil.png", image_bytes()), ("ok.png", image_bytes()),
                                          ("big.png", b"0" * 5000)])
    source = RarPageSource(path, SourceLimits(max_file_bytes=4000))
    entries, skipped = source.list_entries()
    assert [e.locator for e in entries] == ["ok.png"]
    assert {s.locator for s in skipped} == {"../evil.png", "big.png"}
    assert source.read("ok.png") == image_bytes()
    assert not (tmp_path / "evil.png").exists()


def test_too_many_files_or_too_large_is_refused(tmp_path):
    path = make_rar5(tmp_path / "x.rar", [(f"{n}.png", b"1234") for n in range(5)])
    with pytest.raises(UnsafeArchiveError):
        RarPageSource(path, SourceLimits(max_entries=3)).list_entries()
    with pytest.raises(UnsafeArchiveError):
        RarPageSource(path, SourceLimits(max_total_bytes=10)).list_entries()


def test_a_damaged_file_says_so(tmp_path):
    path = tmp_path / "broken.cbr"
    path.write_bytes(b"Rar!\x1a\x07\x01\x00 this is not really a RAR file")
    with pytest.raises(CorruptArchiveError):
        RarPageSource(path).list_entries()


def test_only_the_last_few_comics_stay_unpacked(tmp_path, monkeypatch):
    monkeypatch.setattr(rar_source, "KEEP", 2)
    for n in range(4):
        path = make_rar5(tmp_path / f"c{n}.cbr", [("p.png", image_bytes())])
        source = RarPageSource(path)
        source.list_entries()
        source.read("p.png")
    assert len([p for p in cache_root().iterdir() if p.is_dir()]) == 2
