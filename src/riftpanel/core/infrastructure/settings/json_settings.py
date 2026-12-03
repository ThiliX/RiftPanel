"""Typed application settings saved as JSON, written atomically."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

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
}

CHOICES: dict[str, set[str]] = {
    "page_mode": {"single", "double"},
    "reading_direction": {"ltr", "rtl"},
    "page_effect": {"curl", "fold"},
}

RANGES: dict[str, tuple[float, float]] = {
    "animation_ms": (250, 2000),
    "curl_amount": (0.1, 1.0),
    "shadow_strength": (0.0, 1.0),
    "sound_volume": (0.0, 1.0),
}


def normalise(key: str, value: Any) -> Any:
    """Return a safe value for ``key`` or raise ValueError/TypeError."""
    default = DEFAULTS[key]
    if isinstance(default, bool):
        if not isinstance(value, bool):
            raise TypeError(key)
        return value
    if key in CHOICES:
        if value not in CHOICES[key]:
            raise ValueError(key)
        return value
    low, high = RANGES[key]
    return type(default)(min(high, max(low, float(value))))


class JsonSettings:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._values = dict(DEFAULTS)
        try:
            stored = json.loads(path.read_text("utf-8"))
        except FileNotFoundError:
            return
        except (OSError, ValueError) as error:
            log.warning("Settings could not be read, using defaults: %s", error)
            return
        if not isinstance(stored, dict):
            return
        for key, value in stored.items():
            if key in DEFAULTS:
                try:
                    self._values[key] = normalise(key, value)
                except (TypeError, ValueError):
                    log.warning("Ignored invalid setting %s", key)

    def get(self, key: str) -> Any:
        return self._values[key]

    def set(self, key: str, value: Any) -> bool:
        """Store a value. Returns False when nothing changed."""
        value = normalise(key, value)
        if self._values[key] == value:
            return False
        self._values[key] = value
        return True

    def save(self) -> None:
        temporary = self._path.with_suffix(".tmp")
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text(json.dumps(self._values, indent=2), "utf-8")
            temporary.replace(self._path)
        except OSError as error:
            log.error("Settings could not be saved: %s", error)
