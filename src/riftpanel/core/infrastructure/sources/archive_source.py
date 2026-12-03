"""Reads pages straight out of CBZ/ZIP files; nothing is ever extracted to disk."""

from __future__ import annotations

import lzma
import threading
import zipfile
import zlib
from pathlib import Path

from ...domain.books import join_location
from ...domain.enums import SourceType
from ...domain.exceptions import CorruptArchiveError, SourceUnavailableError, UnsafeArchiveError
from ...domain.models import SkippedFile, SourceEntry
from .limits import SourceLimits, is_image_name, is_system_path

_ENCRYPTED = 0x1
_RATIO_CHECK_FROM = 1024 * 1024
_READ_ERRORS = (
    zipfile.BadZipFile, zlib.error, lzma.LZMAError, EOFError, OSError, RuntimeError, NotImplementedError,
)


def _is_unsafe(name: str) -> bool:
    return name.startswith("/") or "\\" in name or ":" in name or ".." in name.split("/")


class ArchivePageSource:
    source_type = SourceType.ARCHIVE

    def __init__(self, path: Path, limits: SourceLimits | None = None, folder: str = "") -> None:
        self._limits = limits or SourceLimits()
        self._lock = threading.Lock()
        self._folder = folder
        self.location = join_location(str(path.resolve()), folder)
        self.title = path.stem
        try:
            self._zip = zipfile.ZipFile(path)
        except FileNotFoundError as error:
            raise SourceUnavailableError(f"The archive could not be found: {path}") from error
        except (zipfile.BadZipFile, NotImplementedError, ValueError) as error:
            raise CorruptArchiveError("This archive is damaged or not a real ZIP/CBZ file.") from error
        except OSError as error:
            raise SourceUnavailableError(f"The archive cannot be opened: {path}") from error
        self._members: dict[str, zipfile.ZipInfo] | None = None

    def list_entries(self) -> tuple[list[SourceEntry], list[SkippedFile]]:
        infos = self._zip.infolist()
        if len(infos) > self._limits.max_entries:
            raise UnsafeArchiveError(
                f"This archive holds more than {self._limits.max_entries} files, so it was refused."
            )
        entries: list[SourceEntry] = []
        skipped: list[SkippedFile] = []
        members: dict[str, zipfile.ZipInfo] = {}
        total = 0
        for info in infos:
            name = info.filename
            if info.is_dir() or not is_image_name(name):
                continue
            # zipfile tidies '\\' on Windows, so the name as stored is checked as well.
            if _is_unsafe(info.orig_filename) or _is_unsafe(name):
                skipped.append(SkippedFile(name, "The file path is unsafe."))
                continue
            if is_system_path(name):
                continue
            if info.flag_bits & _ENCRYPTED:
                skipped.append(SkippedFile(name, "The file is password protected."))
                continue
            if info.file_size > self._limits.max_file_bytes:
                skipped.append(SkippedFile(name, "The file is too large."))
                continue
            if (
                info.file_size > _RATIO_CHECK_FROM
                and info.file_size / max(1, info.compress_size) > self._limits.max_compression_ratio
            ):
                skipped.append(SkippedFile(name, "The compression looks suspicious."))
                continue
            if name in members:
                skipped.append(SkippedFile(name, "The archive contains this name twice."))
                continue
            total += info.file_size
            if total > self._limits.max_total_bytes:
                raise UnsafeArchiveError("This archive is too large once unpacked, so it was refused.")
            members[name] = info
            entries.append(SourceEntry(name, info.file_size))
        self._members = members
        return entries, skipped

    def read(self, locator: str) -> bytes:
        if self._members is None:
            self.list_entries()
        info = (self._members or {}).get(locator)
        if info is None:
            raise SourceUnavailableError(f"Page missing from archive: {locator}")
        limit = self._limits.max_file_bytes
        try:
            with self._lock, self._zip.open(info) as member:
                # Declared sizes can lie, so the read itself is bounded too.
                data = member.read(limit + 1)
        except _READ_ERRORS as error:
            raise CorruptArchiveError(f"This page is damaged inside the archive: {locator}") from error
        except ValueError as error:  # archive already closed
            raise SourceUnavailableError("The archive is closed.") from error
        if len(data) > limit:
            raise UnsafeArchiveError(f"Page file is too large: {locator}")
        return data

    def read_info(self) -> bytes | None:
        limit = self._limits.max_info_bytes
        try:
            for info in self._zip.infolist():
                if self._folder and not info.filename.startswith(self._folder + "/"):
                    continue
                if info.filename.rsplit("/", 1)[-1].lower() != "comicinfo.xml" or info.file_size > limit:
                    continue
                with self._lock, self._zip.open(info) as member:
                    data = member.read(limit + 1)
                return data if len(data) <= limit else None
        except (*_READ_ERRORS, ValueError):
            pass
        return None

    def close(self) -> None:
        with self._lock:
            self._zip.close()
