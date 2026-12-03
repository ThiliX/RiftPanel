"""Reads pages from a folder of images. Never writes to it."""

from __future__ import annotations

import os
from pathlib import Path

from ...domain.books import join_location
from ...domain.enums import SourceType
from ...domain.exceptions import SourceUnavailableError, UnsafeArchiveError
from ...domain.models import SkippedFile, SourceEntry
from .limits import SourceLimits, is_image_name, is_system_path


class FolderPageSource:
    source_type = SourceType.FOLDER

    def __init__(self, path: Path, limits: SourceLimits | None = None, folder: str = "") -> None:
        self._root = path.resolve()
        self._limits = limits or SourceLimits()
        if not self._root.is_dir():
            raise SourceUnavailableError(f"The folder could not be found: {path}")
        self._folder = folder
        self.location = join_location(str(self._root), folder)
        self.title = self._root.name or str(self._root)

    def list_entries(self) -> tuple[list[SourceEntry], list[SkippedFile]]:
        entries: list[SourceEntry] = []
        skipped: list[SkippedFile] = []
        for directory, _, files in os.walk(self._root, followlinks=False):
            for name in files:
                path = Path(directory, name)
                locator = path.relative_to(self._root).as_posix()
                if not is_image_name(name) or is_system_path(locator):
                    continue
                if len(entries) >= self._limits.max_entries:
                    raise UnsafeArchiveError(
                        f"This folder holds more than {self._limits.max_entries} images. "
                        "Choose the folder of a single comic."
                    )
                try:
                    size = path.stat().st_size
                except OSError:
                    skipped.append(SkippedFile(locator, "The file cannot be read."))
                    continue
                if size > self._limits.max_file_bytes:
                    skipped.append(SkippedFile(locator, "The file is too large."))
                    continue
                entries.append(SourceEntry(locator, size))
        return entries, skipped

    def read(self, locator: str) -> bytes:
        path = (self._root / locator).resolve()
        if not path.is_relative_to(self._root):
            raise SourceUnavailableError("The page is outside its comic folder.")
        try:
            with path.open("rb") as file:
                data = file.read(self._limits.max_file_bytes + 1)
        except OSError as error:
            raise SourceUnavailableError(f"Page file unavailable: {locator}") from error
        if len(data) > self._limits.max_file_bytes:
            raise SourceUnavailableError(f"Page file is too large: {locator}")
        return data

    def read_info(self) -> bytes | None:
        try:
            path = (self._root / self._folder / "ComicInfo.xml").resolve()
            if not path.is_relative_to(self._root) or path.stat().st_size > self._limits.max_info_bytes:
                return None
            return path.read_bytes()
        except OSError:
            return None

    def close(self) -> None:
        """Nothing is held open."""
