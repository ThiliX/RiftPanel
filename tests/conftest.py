from __future__ import annotations

import io
import os
import zipfile
from pathlib import Path

import pytest
from PIL import Image

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")


def image_bytes(fmt: str = "PNG", size=(60, 90), color="navy", **kw) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, fmt, **kw)
    return buffer.getvalue()


@pytest.fixture
def comic_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "My Comic"
    folder.mkdir()
    for n in (1, 2, 3, 10, 11):
        (folder / f"page{n}.png").write_bytes(image_bytes())
    (folder / "notes.txt").write_text("not a page")
    return folder


@pytest.fixture
def make_zip(tmp_path: Path):
    def build(members, name="comic.cbz", compression=zipfile.ZIP_STORED) -> Path:
        path = tmp_path / name
        with zipfile.ZipFile(path, "w", compression) as archive:
            for member, data in members:
                archive.writestr(member, data)
        return path

    return build


@pytest.fixture(autouse=True)
def no_text_reader(monkeypatch):
    """Windows' text reader is slow to start, so tests that need text supply their own."""
    from riftpanel.core.infrastructure.text import page_text

    monkeypatch.setattr(page_text, "read_pages", lambda pictures, cancelled=None: [])


@pytest.fixture(autouse=True)
def comics_folder(tmp_path, monkeypatch):
    """Downloads never land in the real Documents folder."""
    monkeypatch.setenv("RIFTPANEL_COMICS", str(tmp_path / "Downloaded comics"))
    monkeypatch.setenv("RIFTPANEL_RAR_CACHE", str(tmp_path / "rar cache"))  # unpacked CBR files
