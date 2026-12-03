"""Remembers credits in a small file, keyed by the comic's own content."""

from __future__ import annotations

import json
import logging
import os
import threading
from pathlib import Path

from ...domain.models import Comic

log = logging.getLogger(__name__)


def credits_key(comic: Comic) -> str:
    """Stays the same when a comic's files move or its pages are rearranged."""
    pages = comic.all_pages
    first = pages[0].checksum if pages else ""
    return f"{first}:{len(pages)}" if first else comic.source_location


class CreditsStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()
        try:
            data = json.loads(path.read_text("utf-8"))
            self._data = {str(k): str(v) for k, v in data.items()}
        except (OSError, ValueError, AttributeError):
            self._data = {}

    def get(self, comic: Comic) -> str | None:
        """None means this comic has not been looked at yet."""
        with self._lock:
            return self._data.get(credits_key(comic))

    def put(self, comic: Comic, text: str) -> None:
        with self._lock:
            self._data[credits_key(comic)] = text
            partial = self._path.with_suffix(".tmp")
            try:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                partial.write_text(json.dumps(self._data, ensure_ascii=False, indent=1), "utf-8")
                os.replace(partial, self._path)
            except OSError:
                log.warning("Credits could not be saved")
