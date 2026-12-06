"""Typed application settings stored in the library database."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from ...domain.exceptions import LibraryError
from ..database.connection import Database

log = logging.getLogger(__name__)

DEFAULTS: dict[str, Any] = {
    "page_mode": "double",
    "reading_direction": "ltr",
    "cover_alone": True,
    "page_effect": "curl",
    "animation_ms": 850,
    "curl_amount": 0.5,
    "shadow_strength": 0.6,
    "sound_enabled": True,
    "sound_volume": 0.6,
    "sound_page_turn": True,
    "sound_book_open": True,
    "sound_book_close": True,
    "sound_bookmark": True,
    "cover_size": "medium",
    "reduce_motion": False,
    "cache_mb": 320,
    "energy_enabled": True,
    "energy_intensity": 0.7,
    "energy_speed": 1.0,
    "start_screen": "home",
    "internet_enabled": False,  # nothing goes online until the user says so
    "sync_progress": True,  # reading places shared with the user's own Komga and Kavita servers
    "download_folder": "",  # empty: Documents\\RiftPanel\\Comics
}

FREE_TEXT = {"download_folder"}

SECTIONS: dict[str, tuple[str, ...]] = {
    "reading": ("page_mode", "reading_direction", "cover_alone"),
    "turn": ("page_effect", "animation_ms", "curl_amount", "shadow_strength"),
    "sound": (
        "sound_enabled", "sound_volume", "sound_page_turn", "sound_book_open", "sound_book_close", "sound_bookmark",
    ),
    "look": ("energy_enabled", "energy_intensity", "energy_speed", "reduce_motion"),
    "library": ("cover_size", "start_screen"),
    "storage": ("cache_mb",),
}

CHOICES: dict[str, set[str]] = {
    "page_mode": {"single", "double"},
    "reading_direction": {"ltr", "rtl"},
    "start_screen": {"home", "library"},
    "cover_size": {"small", "medium", "large"},
    "page_effect": {"curl", "fold", "none"},
}

RANGES: dict[str, tuple[float, float]] = {
    "animation_ms": (250, 2000),
    "curl_amount": (0.1, 1.0),
    "shadow_strength": (0.0, 1.0),
    "sound_volume": (0.0, 1.0),
    "energy_intensity": (0.1, 1.0),
    "energy_speed": (0.0, 2.0),
    "cache_mb": (128, 1024),
}


def normalise(key: str, value: Any) -> Any:
    """Return a safe value for ``key`` or raise ValueError/TypeError."""
    default = DEFAULTS[key]
    if isinstance(default, bool):
        if not isinstance(value, bool):
            raise TypeError(key)
        return value
    if key in FREE_TEXT:
        if not isinstance(value, str) or len(value) > 500 or "\x00" in value:
            raise ValueError(key)
        return value
    if key in CHOICES:
        if value not in CHOICES[key]:
            raise ValueError(key)
        return value
    low, high = RANGES[key]
    return type(default)(min(high, max(low, float(value))))


class AppSettings:
    def __init__(self, database: Database, old_file: Path | None = None) -> None:
        """``old_file`` is the JSON file used by 0.1, read once if nothing is stored."""
        self._db = database
        self._values = dict(DEFAULTS)
        stored: dict[str, Any] = {}
        for row in database.query("SELECT key, value FROM settings"):
            try:
                stored[row["key"]] = json.loads(row["value"])
            except ValueError:
                log.warning("Ignored unreadable setting %s", row["key"])
        if not stored and old_file is not None:
            stored = self._read_old(old_file)
        for key, value in stored.items():
            if key in DEFAULTS:
                try:
                    self._values[key] = normalise(key, value)
                except (TypeError, ValueError):
                    log.warning("Ignored invalid setting %s", key)

    @staticmethod
    def _read_old(path: Path) -> dict[str, Any]:
        try:
            stored = json.loads(path.read_text("utf-8"))
        except (OSError, ValueError):
            return {}
        return stored if isinstance(stored, dict) else {}

    def get(self, key: str) -> Any:
        return self._values[key]

    def set(self, key: str, value: Any) -> bool:
        """Change a value. Returns False when nothing changed."""
        value = normalise(key, value)
        if self._values[key] == value:
            return False
        self._values[key] = value
        return True

    def save(self) -> None:
        try:
            with self._db.transaction() as tx:
                tx.executemany(
                    "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                    [(key, json.dumps(value)) for key, value in self._values.items()],
                )
        except LibraryError as error:
            log.error("Settings could not be saved: %s", error)
