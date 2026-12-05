"""Watch folders: what counts as a new comic, and what is left alone."""

import os
import time

import pytest

from riftpanel.core.application.services import watch_service
from riftpanel.core.application.services.watch_service import WatchService, known_places
from riftpanel.core.domain.exceptions import RiftPanelError

LATER = time.time() + 3600  # the clock an hour on: every file has settled


def comic_file(path, data=b"x" * 10):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def picture_folder(path, pages=3):
    for n in range(pages):
        comic_file(path / f"page{n}.jpg")
    return path


def nothing_known(path):
    return False


def service(tmp_path, clock=lambda: LATER):
    return WatchService(tmp_path / "watch.json", clock)


def test_comic_files_and_picture_folders_are_found(tmp_path):
    root = tmp_path / "Comics"
    comic_file(root / "Saga 1.cbz")
    comic_file(root / "Series" / "Saga 2.cbr")
    comic_file(root / "notes.txt")
    picture_folder(root / "Series" / "Issue 3")
    comic_file(root / "Lonely" / "cover.jpg")  # one picture is not a comic
    watch = service(tmp_path)
    watch.add_folder(root)
    found = sorted(f.path.name for f in watch.find_new(nothing_known))
    assert found == ["Issue 3", "Saga 1.cbz", "Saga 2.cbr"]


def test_a_file_still_being_copied_waits(tmp_path):
    root = tmp_path / "Comics"
    comic_file(root / "Saga 1.cbz")
    watch = service(tmp_path, clock=time.time)  # now: the file changed a moment ago
    watch.add_folder(root)
    assert watch.find_new(nothing_known) == []


def test_comics_already_in_the_library_are_skipped(tmp_path):
    root = tmp_path / "Comics"
    saga = comic_file(root / "Saga 1.cbz")
    split = comic_file(root / "Set.zip")
    watch = service(tmp_path)
    watch.add_folder(root)
    known = known_places([str(saga.resolve()).upper(), str(split.resolve()) + "|Book 1"])  # any case; split books count
    assert watch.find_new(known) == []


def test_a_removed_comic_is_not_added_again_until_it_changes(tmp_path):
    root = tmp_path / "Comics"
    saga = comic_file(root / "Saga 1.cbz")
    watch = service(tmp_path)
    watch.add_folder(root)
    first = watch.find_new(nothing_known)
    watch.remember(first[0])  # added, then removed from the library by the user
    assert service(tmp_path).find_new(nothing_known) == []  # remembered after a restart too
    comic_file(saga, b"y" * 20)  # a new version of the file
    os.utime(saga, (LATER - 100, LATER - 100))
    assert [f.path.name for f in service(tmp_path).find_new(nothing_known)] == ["Saga 1.cbz"]


def test_folders_are_kept_and_limited(tmp_path, monkeypatch):
    root = tmp_path / "Comics"
    root.mkdir()
    watch = service(tmp_path)
    watch.add_folder(root)
    watch.add_folder(root)  # once only
    assert service(tmp_path).folders() == [str(root.resolve())]
    with pytest.raises(RiftPanelError):
        watch.add_folder(tmp_path / "missing")
    monkeypatch.setattr(watch_service, "MAX_FOLDERS", 1)
    other = tmp_path / "Other"
    other.mkdir()
    with pytest.raises(RiftPanelError):
        watch.add_folder(other)
    watch.remove_folder(str(root.resolve()))
    assert service(tmp_path).folders() == []


def test_only_so_deep(tmp_path, monkeypatch):
    monkeypatch.setattr(watch_service, "MAX_DEPTH", 2)
    root = tmp_path / "Comics"
    comic_file(root / "a" / "b" / "near.cbz")
    comic_file(root / "a" / "b" / "c" / "far.cbz")
    watch = service(tmp_path)
    watch.add_folder(root)
    assert [f.path.name for f in watch.find_new(nothing_known)] == ["near.cbz"]
