"""Chooses a page source for a path. Register new formats here."""

from __future__ import annotations

from pathlib import Path

from ...application.ports.page_source import PageSource
from ...domain.exceptions import SourceUnavailableError, UnsupportedSourceError
from .archive_source import ArchivePageSource
from .folder_source import FolderPageSource
from .limits import ARCHIVE_EXTENSIONS, SourceLimits


def open_source(path: str | Path, limits: SourceLimits | None = None) -> PageSource:
    path = Path(path)
    if path.is_dir():
        return FolderPageSource(path, limits)
    if not path.exists():
        raise SourceUnavailableError(f"Nothing was found at {path}")
    if path.suffix.lower() in ARCHIVE_EXTENSIONS:
        return ArchivePageSource(path, limits)
    raise UnsupportedSourceError("RiftPanel opens image folders, CBZ files and ZIP files.")
