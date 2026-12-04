"""The internet switch, and whether each approved service can be reached."""

from __future__ import annotations

import logging
import threading

from PySide6.QtCore import Property, QObject, Signal, Slot

from ...core.application.services.internet_service import InternetService
from ...core.domain.exceptions import RiftPanelError
from ...core.domain.network import SERVICES, InternetOffError, RequestCancelledError
from .settings_viewmodel import SettingsViewModel

log = logging.getLogger(__name__)


class InternetViewModel(QObject):
    changed = Signal()
    _checked = Signal(int, str, str)  # check, service, result: worker thread -> UI thread

    def __init__(self, internet: InternetService, settings: SettingsViewModel, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._internet, self._settings = internet, settings
        self._results: dict[str, str] = {}
        self._waiting: set[str] = set()
        self._check_id = 0
        self._was = settings.value("internet_enabled")
        self._checked.connect(self._on_checked)
        settings.changed.connect(self._on_settings)

    @Slot()
    def _on_settings(self) -> None:
        now = self._settings.value("internet_enabled")
        if now != self._was:
            self._was = now
            self._check_id += 1
            self._results, self._waiting = {}, set()
            self.changed.emit()

    @Slot()
    def check(self) -> None:
        if self._waiting or not self._settings.value("internet_enabled"):
            return
        self._check_id += 1
        number = self._check_id
        self._results, self._waiting = {}, {s.key for s in SERVICES if not s.needs_key}
        self.changed.emit()
        for service in [s for s in SERVICES if not s.needs_key]:
            def work(service=service) -> None:
                try:
                    self._internet.text(service, service.check_url)
                    result = "Connected"
                except (InternetOffError, RequestCancelledError):
                    result = ""
                except RiftPanelError as error:
                    result = str(error)
                except Exception:
                    log.exception("Connection check failed")
                    result = "Something went wrong."
                try:
                    self._checked.emit(number, service.key, result)
                except RuntimeError:
                    pass  # the app is closing

            threading.Thread(target=work, name="internet", daemon=True).start()

    @Slot(int, str, str)
    def _on_checked(self, number: int, key: str, result: str) -> None:
        if number == self._check_id:
            self._results[key] = result
            self._waiting.discard(key)
            self.changed.emit()

    def _services(self) -> list[dict]:
        return [
            {"name": s.name, "purpose": s.purpose, "host": s.hosts[0], "checking": s.key in self._waiting,
             "result": self._results.get(s.key, ""), "works": self._results.get(s.key) == "Connected"}
            for s in SERVICES if not s.needs_key
        ]

    services = Property("QVariantList", _services, notify=changed)
    checking = Property(bool, lambda self: bool(self._waiting), notify=changed)
