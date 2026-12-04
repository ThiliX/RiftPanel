"""Chooses a page source for a path. Register new formats here."""

from __future__ import annotations

from pathlib import Path

from ...application.ports.page_source import PageSource
from ...domain.books import split_location
from ...domain.exceptions import SourceUnavailableError, UnsupportedSourceError
from .archive_source import ArchivePageSource
from .folder_source import FolderPageSource
from .limits import RAR_EXTENSIONS, ZIP_EXTENSIONS, SourceLimits
from .rar_source import RarPageSource


def open_source(path: str | Path, limits: SourceLimits | None = None) -> PageSource:
    # A book kept with others in one file is "file|folder inside".
    name, folder = split_location(str(path))
    folder = folder.replace("\\", "/")
    path = Path(name)
    if path.is_dir():
        return FolderPageSource(path, limits, folder)
    if not path.exists():
        raise SourceUnavailableError(f"Nothing was found at {path}")
    if path.suffix.lower() in ZIP_EXTENSIONS:
        return ArchivePageSource(path, limits, folder)
    if path.suffix.lower() in RAR_EXTENSIONS:
        return RarPageSource(path, limits, folder)
    raise UnsupportedSourceError("RiftPanel opens image folders and CBZ, ZIP, CBR and RAR files.")
