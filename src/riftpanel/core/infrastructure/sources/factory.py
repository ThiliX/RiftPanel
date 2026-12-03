"""Chooses a page source for a path. Register new formats here."""

from __future__ import annotations

from pathlib import Path

from ...application.ports.page_source import PageSource
from ...domain.books import split_location
from ...domain.exceptions import SourceUnavailableError, UnsupportedSourceError
from .archive_source import ArchivePageSource
from .folder_source import FolderPageSource
from .limits import ARCHIVE_EXTENSIONS, SourceLimits


def open_source(path: str | Path, limits: SourceLimits | None = None) -> PageSource:
    # A book kept with others in one file is "file|folder inside".
    name, folder = split_location(str(path))
    folder = folder.replace("\\", "/")
    path = Path(name)
    if path.is_dir():
        return FolderPageSource(path, limits, folder)
    if not path.exists():
        raise SourceUnavailableError(f"Nothing was found at {path}")
    if path.suffix.lower() in ARCHIVE_EXTENSIONS:
        return ArchivePageSource(path, limits, folder)
    raise UnsupportedSourceError("RiftPanel opens image folders, CBZ files and ZIP files.")
