"""Sending a comic into the folder a comic server watches."""

import zipfile
from dataclasses import replace

import pytest
from conftest import image_bytes

from riftpanel.core.application.services.import_service import ImportService
from riftpanel.core.application.services.send_service import SendCancelledError, can_write, send_comic
from riftpanel.core.domain.books import find_books, separate
from riftpanel.core.domain.exceptions import RiftPanelError
from riftpanel.core.infrastructure.imaging.processor import PillowImageProcessor
from riftpanel.core.infrastructure.sources.factory import open_source


def scan(path):
    source = open_source(path)
    try:
        return ImportService(PillowImageProcessor()).scan(source).comic
    finally:
        source.close()


def names(path):
    with zipfile.ZipFile(path) as archive:
        return archive.namelist()


def test_a_cbz_is_copied_as_it_is(make_zip, tmp_path):
    original = make_zip([(f"p{n}.png", image_bytes()) for n in range(3)], "Hero 1.cbz")
    comic = scan(original)
    sent = send_comic(comic, tmp_path / "server", open_source)
    assert sent.name == "Hero 1.cbz" and sent.read_bytes() == original.read_bytes()
    again = send_comic(comic, tmp_path / "server", open_source)
    assert again.name == "Hero 1 (2).cbz" and sent.read_bytes() == original.read_bytes()  # nothing replaced


def test_a_folder_is_packed_in_reading_order(comic_folder, tmp_path):
    comic = scan(comic_folder)
    comic = replace(comic, pages=comic.pages[::-1][:4], excluded=comic.pages[::-1][4:])  # reordered, one left out
    seen = []
    sent = send_comic(comic, tmp_path / "server", open_source, seen.append)
    assert names(sent) == ["page0001.png", "page0002.png", "page0003.png", "page0004.png"]
    with zipfile.ZipFile(sent) as archive:
        assert archive.read("page0001.png") == (comic_folder / comic.pages[0].locator).read_bytes()
    assert seen[-1] == 1.0
    assert not list((tmp_path / "server").glob("*.part"))


def test_one_book_of_a_bigger_file(make_zip, tmp_path):
    members = [(f"Set/Bat {b:03}/{n}.png", image_bytes(color=(b * 50, n * 20, 9))) for b in (1, 2) for n in range(9)]
    whole = scan(make_zip(members, "Set.zip"))
    second = separate(whole, find_books(whole.all_pages))[1]
    sent = send_comic(second, tmp_path / "server", open_source)
    assert sent.name.startswith("Bat") and len(names(sent)) == 9


def test_stopping_leaves_nothing(comic_folder, tmp_path):
    with pytest.raises(SendCancelledError):
        send_comic(scan(comic_folder), tmp_path / "server", open_source, cancelled=lambda: True)
    assert list((tmp_path / "server").iterdir()) == []


def test_an_unusable_folder(comic_folder, tmp_path):
    blocker = tmp_path / "file.txt"
    blocker.write_text("not a folder")
    assert not can_write(blocker / "inside")
    with pytest.raises(RiftPanelError):
        send_comic(scan(comic_folder), blocker / "inside", open_source)
    assert can_write(tmp_path / "fine")
