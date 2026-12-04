"""Reads CBR/RAR comics with the tar.exe (bsdtar) that comes with Windows.

RAR can't be read page by page cheaply (many are "solid"), so the comic is checked
against the same limits as a ZIP, then unpacked once into a private cache folder.
The last few comics stay there, so opening one again is instant."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

from ...domain.books import join_location
from ...domain.enums import SourceType
from ...domain.exceptions import CorruptArchiveError, SourceUnavailableError, UnsafeArchiveError, UnsupportedSourceError
from ...domain.models import SkippedFile, SourceEntry
from .limits import SourceLimits, is_image_name, is_system_path

KEEP = 4  # unpacked comics kept in the cache
_NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW: no console flashes up
_LOCK = threading.Lock()  # one unpacking or tidying at a time


def tar_program() -> Path | None:
    """Windows' own bsdtar, which reads RAR. Never the GNU tar from Git or elsewhere."""
    found = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "tar.exe"
    return found if found.is_file() else None


def cache_root() -> Path:
    override = os.environ.get("RIFTPANEL_RAR_CACHE")
    return Path(override) if override else Path(tempfile.gettempdir()) / "RiftPanel" / "rar"


def _is_unsafe(name: str) -> bool:
    return name.startswith("/") or "\\" in name or ":" in name or ".." in name.split("/")


def _run(arguments: list[str], timeout: float) -> subprocess.CompletedProcess:
    tar = tar_program()
    if tar is None:
        raise UnsupportedSourceError("This copy of Windows can't open RAR files. Windows 11 can.")
    try:
        return subprocess.run(
            [str(tar), *arguments], capture_output=True, timeout=timeout,
            creationflags=_NO_WINDOW if os.name == "nt" else 0, check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise CorruptArchiveError("This RAR file took too long to open.") from error
    except OSError as error:
        raise SourceUnavailableError("Windows' archive tool couldn't be started.") from error


def parse_listing(text: str) -> list[tuple[str, int]]:
    """bsdtar's verbose listing: "-rw-r--r--  0 0 0  1234 Jan 01  2020 name with spaces"."""
    found = []
    for line in text.splitlines():
        parts = line.split(None, 8)
        if len(parts) < 9 or parts[0].startswith("d"):
            continue
        try:
            size = int(parts[4])
        except ValueError:
            continue
        found.append((parts[8], size))
    return found


class RarPageSource:
    source_type = SourceType.ARCHIVE

    def __init__(self, path: Path, limits: SourceLimits | None = None, folder: str = "") -> None:
        self._limits = limits or SourceLimits()
        self._path = path
        self._folder = folder
        self.location = join_location(str(path.resolve()), folder)
        self.title = path.stem
        try:
            stat = path.stat()
        except OSError as error:
            raise SourceUnavailableError(f"The archive could not be found: {path}") from error
        key = f"{path.resolve()}|{stat.st_size}|{stat.st_mtime_ns}"
        self._dir = cache_root() / hashlib.sha1(key.encode()).hexdigest()[:20]
        self._members: dict[str, int] | None = None
        self._unpacked = False

    # -- what is inside ----------------------------------------------------------------
    def _listing(self) -> list[tuple[str, int]]:
        result = _run(["-tvf", str(self._path)], 60)
        if result.returncode != 0:
            message = result.stderr.decode("utf-8", "replace").casefold()
            if "passphrase" in message or "encrypt" in message or "password" in message:
                raise CorruptArchiveError("This RAR file is password protected.")
            raise CorruptArchiveError("This RAR file is damaged or not a real RAR/CBR file.")
        listing = parse_listing(result.stdout.decode("utf-8", "replace"))
        if not listing:
            raise CorruptArchiveError("This RAR file is damaged or empty.")
        return listing

    def list_entries(self) -> tuple[list[SourceEntry], list[SkippedFile]]:
        listing = self._listing()
        if len(listing) > self._limits.max_entries:
            raise UnsafeArchiveError(f"This archive holds more than {self._limits.max_entries} files, so it was refused.")
        if sum(size for _, size in listing) > self._limits.max_total_bytes:
            raise UnsafeArchiveError("This archive is too large once unpacked, so it was refused.")
        entries: list[SourceEntry] = []
        skipped: list[SkippedFile] = []
        members: dict[str, int] = {}
        for name, size in listing:
            if not is_image_name(name) or is_system_path(name):
                continue
            if _is_unsafe(name):
                skipped.append(SkippedFile(name, "The file path is unsafe."))
                continue
            if size > self._limits.max_file_bytes:
                skipped.append(SkippedFile(name, "The file is too large."))
                continue
            if name in members:
                skipped.append(SkippedFile(name, "The archive contains this name twice."))
                continue
            members[name] = size
            entries.append(SourceEntry(name, size))
        self._members = members
        return entries, skipped

    # -- unpacking, once ------------------------------------------------------------------
    def _unpack(self) -> None:
        if self._unpacked:
            return
        with _LOCK:
            if not self._dir.is_dir():
                if self._members is None:
                    self.list_entries()
                partial = self._dir.with_name(self._dir.name + ".part")
                shutil.rmtree(partial, ignore_errors=True)
                partial.mkdir(parents=True, exist_ok=True)
                # bsdtar refuses absolute paths and ".." on its own (and then reports an error),
                # so what counts is that every page that passed the checks came out.
                _run(["-xf", str(self._path), "-C", str(partial)], 300)
                if not all((partial / name).is_file() for name in self._members or {}):
                    shutil.rmtree(partial, ignore_errors=True)
                    raise CorruptArchiveError("This RAR file couldn't be unpacked. It may be damaged or password protected.")
                os.replace(partial, self._dir)
            try:
                os.utime(self._dir)  # most recently used
            except OSError:
                pass
            self._tidy()
        self._unpacked = True

    def _tidy(self) -> None:
        """Keep only the most recently used unpacked comics."""
        try:
            folders = [p for p in cache_root().iterdir() if p.is_dir()]
        except OSError:
            return
        folders.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        for old in folders[KEEP:]:
            if old != self._dir:
                shutil.rmtree(old, ignore_errors=True)

    def _file(self, locator: str) -> Path:
        target = (self._dir / locator).resolve()
        if self._dir.resolve() not in target.parents:
            raise UnsafeArchiveError(f"Unsafe page path: {locator}")
        return target

    def read(self, locator: str) -> bytes:
        if self._members is None:
            self.list_entries()
        if locator not in (self._members or {}):
            raise SourceUnavailableError(f"Page missing from archive: {locator}")
        self._unpack()
        limit = self._limits.max_file_bytes
        try:
            with self._file(locator).open("rb") as page:
                data = page.read(limit + 1)
        except OSError as error:
            self._unpacked = False  # the cache was tidied away by another window: unpack again next time
            raise SourceUnavailableError(f"This page couldn't be read: {locator}") from error
        if len(data) > limit:
            raise UnsafeArchiveError(f"Page file is too large: {locator}")
        return data

    def read_info(self) -> bytes | None:
        limit = self._limits.max_info_bytes
        try:
            listing = self._listing()
        except (CorruptArchiveError, SourceUnavailableError, UnsupportedSourceError):
            return None
        for name, size in listing:
            if self._folder and not name.startswith(self._folder + "/"):
                continue
            if name.rsplit("/", 1)[-1].lower() != "comicinfo.xml" or size > limit or _is_unsafe(name):
                continue
            result = _run(["-xOf", str(self._path), name], 60)
            return result.stdout if result.returncode == 0 and len(result.stdout) <= limit else None
        return None

    def close(self) -> None:
        pass  # nothing held open; the unpacked pages stay cached for next time


__all__ = ["KEEP", "RarPageSource", "cache_root", "parse_listing", "tar_program"]
