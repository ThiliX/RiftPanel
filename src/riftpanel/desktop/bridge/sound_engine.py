"""Plays short effects. Every failure is silent: sound is never required."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Slot

from ..viewmodels.settings_viewmodel import SettingsViewModel

log = logging.getLogger(__name__)

EFFECTS = ("page_turn", "book_open", "book_close", "bookmark")


class SoundEngine(QObject):
    def __init__(self, directory: Path, settings: SettingsViewModel, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._effects = {}
        try:
            from PySide6.QtMultimedia import QSoundEffect

            for name in EFFECTS:
                path = directory / f"{name}.wav"
                if path.is_file():
                    effect = QSoundEffect(self)
                    effect.setSource(QUrl.fromLocalFile(str(path)))
                    self._effects[name] = effect
                else:
                    log.warning("Sound missing: %s", path.name)
        except Exception as error:
            log.warning("Sound is unavailable: %s", error)

    @Slot(str)
    def play(self, name: str) -> None:
        effect = self._effects.get(name)
        settings = self._settings
        if effect is None or not settings.value("sound_enabled") or not settings.value(f"sound_{name}"):
            return
        effect.setVolume(settings.value("sound_volume"))
        effect.play()
