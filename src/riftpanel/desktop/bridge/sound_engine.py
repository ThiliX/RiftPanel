"""Plays short effects. Every failure is silent: sound is never required."""

from __future__ import annotations

import logging
import random
from pathlib import Path

from PySide6.QtCore import QObject, QUrl, Slot

from ..viewmodels.settings_viewmodel import SettingsViewModel

log = logging.getLogger(__name__)

EFFECTS = ("page_turn", "book_open", "book_close", "bookmark")


class SoundEngine(QObject):
    def __init__(self, directory: Path, settings: SettingsViewModel, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._settings = settings
        self._effects: dict[str, list] = {}
        try:
            from PySide6.QtMultimedia import QSoundEffect

            for name in EFFECTS:
                # Several recordings of one effect are numbered: page_turn_1.wav and so on.
                for path in sorted([*directory.glob(f"{name}.wav"), *directory.glob(f"{name}_[0-9]*.wav")]):
                    effect = QSoundEffect(self)
                    effect.setSource(QUrl.fromLocalFile(str(path)))
                    self._effects.setdefault(name, []).append(effect)
                if name not in self._effects:
                    log.warning("Sound missing: %s", name)
        except Exception as error:
            log.warning("Sound is unavailable: %s", error)

    @Slot(str)
    def play(self, name: str) -> None:
        choices = self._effects.get(name)
        settings = self._settings
        if not choices or not settings.value("sound_enabled") or not settings.value(f"sound_{name}"):
            return
        # The one just played goes to the back, so the same turn never sounds twice in a row.
        effect = choices.pop(random.randrange(max(1, len(choices) - 1)))
        choices.append(effect)
        effect.setVolume(settings.value("sound_volume"))
        effect.play()
