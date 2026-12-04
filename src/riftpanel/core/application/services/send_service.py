"""Puts a comic into a folder, such as the one a comic server watches."""

from __future__ import annotations

import os
import zipfile
from collections.abc import Callable
from pathlib import Path

from ...domain.books import split_location
from ...domain.discover import safe_file_name
from ...domain.exceptions import RiftPanelError
from ...domain.models import Comic
from ..ports.page_source import PageSource

Progress = Callable[[float], None]
_CHUNK = 4 * 1024 * 1024


class SendCancelledError(RiftPanelError):
    """The user stopped sending."""


def _free_name(folder: Path, name: str) -> Path:
    """A file name that doesn't replace anything already in the folder."""
    target = folder / f"{name}.cbz"
    number = 2
    while target.exists() or target.with_name(target.name + ".part").exists():
        target = folder / f"{name} ({number}).cbz"
        number += 1
    return target


def send_comic(
    comic: Comic,
    folder: Path,
    open_source: Callable[[str], PageSource],
    progress: Progress = lambda share: None,
    cancelled: Callable[[], bool] = lambda: False,
) -> Path:
    """Copy the comic's own file when it is a whole CBZ or ZIP; otherwise pack its pages,
    in the reader's order, into a new CBZ. Nothing in ``folder`` is ever replaced."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise RiftPanelError("That folder can't be reached. Is the server's drive connected?") from error
    path, inside = split_location(comic.source_location)
    original = Path(path)
    target = _free_name(folder, safe_file_name(comic.title))
    partial = target.with_name(target.name + ".part")
    try:
        if not inside and original.is_file() and original.suffix.lower() in (".cbz", ".zip"):
            total, done = max(1, original.stat().st_size), 0
            with original.open("rb") as source_file, partial.open("wb") as out:
                while data := source_file.read(_CHUNK):
                    if cancelled():
                        raise SendCancelledError("Sending was stopped.")
                    out.write(data)
                    done += len(data)
                    progress(done / total)
        else:
            source = open_source(comic.source_location)
            try:
                source.list_entries()
                pages = comic.pages or comic.all_pages
                with zipfile.ZipFile(partial, "w", zipfile.ZIP_STORED) as archive:
                    for number, page in enumerate(pages, start=1):
                        if cancelled():
                            raise SendCancelledError("Sending was stopped.")
                        extension = page.locator.rsplit(".", 1)[-1].lower() if "." in page.locator else "jpg"
                        archive.writestr(f"page{number:04}.{extension}", source.read(page.locator))
                        progress(number / len(pages))
            finally:
                source.close()
        os.replace(partial, target)
        return target
    except OSError as error:
        raise RiftPanelError("The comic couldn't be saved there. Check the folder and that there's free space.") from error
    finally:
        partial.unlink(missing_ok=True)


def can_write(folder: Path) -> bool:
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / ".riftpanel-test"
        probe.write_bytes(b"")
        probe.unlink()
        return True
    except OSError:
        return False


__all__ = ["SendCancelledError", "can_write", "send_comic"]
