"""Watch folders: new comics in a folder the user chose join the library on their own.

RiftPanel only reads these folders. It remembers every comic it has dealt with, so a comic
the user removed from the library is not added again (unless its file changes)."""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ...domain.exceptions import RiftPanelError
from ...infrastructure.sources.limits import ARCHIVE_EXTENSIONS, is_image_name

log = logging.getLogger(__name__)
Cancelled = Callable[[], bool]

MAX_FOLDERS = 20
MAX_DEPTH = 6  # folders inside a watched folder, then no further
MAX_ENTRIES = 50_000  # files and folders looked at in one check
MAX_NEW = 200  # comics added in one check; the rest come next time
SETTLE_SECONDS = 15.0  # a file changed more recently than this may still be copying
_SKIP = {"$recycle.bin", "system volume information", "__macosx", ".git", "node_modules"}


@dataclass(frozen=True, slots=True)
class Found:
    path: Path
    stamp: str  # size and time of the last change; a new stamp means a new version of the comic


class WatchService:
    def __init__(self, store: Path, clock: Callable[[], float] = time.time) -> None:
        self._store, self._clock = store, clock
        self._lock = threading.Lock()
        self._folders, self._seen = self._load()

    # -- remembering -------------------------------------------------------------------
    def _load(self) -> tuple[list[str], dict[str, str]]:
        try:
            data = json.loads(self._store.read_text("utf-8"))
        except (OSError, ValueError):
            return [], {}
        folders = [str(f) for f in data.get("folders", []) if isinstance(f, str)][:MAX_FOLDERS]
        seen = {str(k): str(v) for k, v in data.get("seen", {}).items()} if isinstance(data.get("seen"), dict) else {}
        return folders, seen

    def _save(self) -> None:
        """Call with the lock held."""
        try:
            self._store.parent.mkdir(parents=True, exist_ok=True)
            partial = self._store.with_suffix(".tmp")
            partial.write_text(json.dumps({"folders": self._folders, "seen": self._seen}), "utf-8")
            os.replace(partial, self._store)
        except OSError:
            log.warning("The watch folder list could not be saved")

    # -- the folders -------------------------------------------------------------------
    def folders(self) -> list[str]:
        with self._lock:
            return list(self._folders)

    def add_folder(self, folder: Path) -> None:
        folder = folder.resolve()
        if not folder.is_dir():
            raise RiftPanelError("That folder can't be found.")
        with self._lock:
            if any(_same(folder, Path(f)) for f in self._folders):
                return
            if len(self._folders) >= MAX_FOLDERS:
                raise RiftPanelError(f"RiftPanel can watch up to {MAX_FOLDERS} folders.")
            self._folders.append(str(folder))
            self._save()

    def remove_folder(self, folder: str) -> None:
        with self._lock:
            self._folders = [f for f in self._folders if f != folder]
            self._save()

    # -- finding new comics ------------------------------------------------------------------
    def find_new(self, in_library: Callable[[str], bool], cancelled: Cancelled = lambda: False) -> list[Found]:
        """Comics in the watched folders that RiftPanel hasn't dealt with yet, oldest change first.
        ``in_library`` answers from a snapshot: the library's database belongs to another thread."""
        found: list[Found] = []
        looked = 0
        now = self._clock()
        for folder in self.folders():
            for path, newest, size in self._candidates(Path(folder), cancelled):
                looked += 1
                if looked > MAX_ENTRIES or cancelled():
                    break
                if now - newest < SETTLE_SECONDS:
                    continue  # still being copied, probably: next time
                key = str(path)
                stamp = f"{size}:{int(newest)}"
                with self._lock:
                    if self._seen.get(key) == stamp:
                        continue
                if in_library(key):
                    self.remember(Found(path, stamp))
                    continue
                found.append(Found(path, stamp))
        found.sort(key=lambda f: f.stamp.split(":")[1])
        return found[:MAX_NEW]

    def remember(self, item: Found) -> None:
        """Dealt with: added, already there, or unreadable. Not tried again until it changes."""
        with self._lock:
            self._seen[str(item.path)] = item.stamp
            self._save()

    def _candidates(self, root: Path, cancelled: Cancelled):
        """Comic files, and folders of pictures, under ``root``: (path, last change, size)."""
        stack = [(root, 0)]
        while stack:
            if cancelled():
                return
            folder, depth = stack.pop()
            try:
                entries = list(os.scandir(folder))
            except OSError:
                continue
            pictures, newest, size = 0, 0.0, 0
            for entry in entries:
                name = entry.name
                if name.startswith(".") or name.lower() in _SKIP:
                    continue
                try:
                    if entry.is_symlink():
                        continue  # never follow links out of the watched folder
                    if entry.is_dir():
                        if depth < MAX_DEPTH:
                            stack.append((Path(entry.path), depth + 1))
                        continue
                    info = entry.stat()
                except OSError:
                    continue
                if Path(name).suffix.lower() in ARCHIVE_EXTENSIONS:
                    yield Path(entry.path), info.st_mtime, info.st_size
                elif is_image_name(name):
                    pictures += 1
                    newest, size = max(newest, info.st_mtime), size + info.st_size
            if pictures >= 2 and folder != root:
                yield folder, newest, size


def _same(a: Path, b: Path) -> bool:
    return os.path.normcase(str(a)) == os.path.normcase(str(b))


def known_places(locations) -> Callable[[str], bool]:
    """A quick "already in the library?" from the library's comic locations. A file split into
    several books ("file|book") counts as there too."""
    from ...domain.books import split_location

    places = set()
    for location in locations:
        places.add(os.path.normcase(location))
        places.add(os.path.normcase(split_location(location)[0]))
    return lambda path: os.path.normcase(path) in places


__all__ = ["Found", "WatchService", "known_places"]
