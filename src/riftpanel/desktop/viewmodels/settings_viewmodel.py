"""Settings as bindable QML properties, saved shortly after they change."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from ...core.infrastructure.settings.app_settings import DEFAULTS, SECTIONS, AppSettings


def _setting(key: str, kind: type, notify: Signal) -> Property:
    return Property(
        kind,
        lambda self: self.value(key),
        lambda self, value: self.set_value(key, value),
        notify=notify,
    )


class SettingsViewModel(QObject):
    changed = Signal()

    def __init__(self, store: AppSettings, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._store = store
        self._timer = QTimer(self, singleShot=True, interval=400)
        self._timer.timeout.connect(store.save)

    def value(self, key: str) -> Any:
        return self._store.get(key)

    def set_value(self, key: str, value: Any) -> None:
        if self._store.set(key, value):
            self._timer.start()
            self.changed.emit()

    @Slot(str)
    def reset(self, section: str) -> None:
        """Put one section back to its defaults."""
        changed = [self._store.set(key, DEFAULTS[key]) for key in SECTIONS.get(section, ())]
        if any(changed):
            self._timer.start()
            self.changed.emit()

    def _modified(self) -> list[str]:
        return [name for name, keys in SECTIONS.items() if any(self.value(k) != DEFAULTS[k] for k in keys)]

    modified = Property("QStringList", _modified, notify=changed)
    downloadFolder = _setting("download_folder", str, changed)
    internetEnabled = _setting("internet_enabled", bool, changed)
    syncProgress = _setting("sync_progress", bool, changed)
    startScreen = _setting("start_screen", str, changed)

    @Slot()
    def flush(self) -> None:
        if self._timer.isActive():
            self._timer.stop()
            self._store.save()

    pageMode = _setting("page_mode", str, changed)
    readingDirection = _setting("reading_direction", str, changed)
    coverAlone = _setting("cover_alone", bool, changed)
    pageEffect = _setting("page_effect", str, changed)
    animationMs = _setting("animation_ms", int, changed)
    curlAmount = _setting("curl_amount", float, changed)
    shadowStrength = _setting("shadow_strength", float, changed)
    soundEnabled = _setting("sound_enabled", bool, changed)
    soundVolume = _setting("sound_volume", float, changed)
    soundPageTurn = _setting("sound_page_turn", bool, changed)
    soundBookOpen = _setting("sound_book_open", bool, changed)
    soundBookClose = _setting("sound_book_close", bool, changed)
    soundBookmark = _setting("sound_bookmark", bool, changed)
    coverSize = _setting("cover_size", str, changed)
    reduceMotion = _setting("reduce_motion", bool, changed)
    energyEnabled = _setting("energy_enabled", bool, changed)
    energyIntensity = _setting("energy_intensity", float, changed)
    energySpeed = _setting("energy_speed", float, changed)
    cacheMb = _setting("cache_mb", int, changed)
