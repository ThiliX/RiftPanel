"""The Downloads panel: queued, running and finished downloads."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices

from ...core.application.services.download_queue import ACTIVE_STATES, DONE, DownloadQueue, Job
from ...core.application.services.import_service import ImportService
from ...core.application.services.library_service import LibraryService
from ...core.domain.exceptions import DuplicateComicError, RiftPanelError
from ...core.infrastructure.sources.factory import open_source
from .library_viewmodel import LibraryViewModel
from .settings_viewmodel import SettingsViewModel

log = logging.getLogger(__name__)


class DownloadsViewModel(QObject):
    changed = Signal()
    _poke = Signal()  # any thread -> UI thread
    _scanned = Signal(str, object, str)  # job id, comic, error
    _checked = Signal(str, bool)  # folder, usable
    _made = Signal(str)  # a folder that is ready to show

    def __init__(self, make_queue: Callable[..., DownloadQueue], importer: ImportService, library: LibraryService,
                 shelf: LibraryViewModel, settings: SettingsViewModel, default_folder: Path,
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.on_added: Callable[[Job, int], None] = lambda job, comic_id: None  # a finished download joined the library
        self._importer, self._library, self._shelf, self._settings = importer, library, shelf, settings
        self._default = default_folder
        self._jobs: list[Job] = []
        self._poke.connect(self._refresh)
        self._scanned.connect(self._on_scanned)
        self._checked.connect(self._on_checked)
        self._made.connect(self._show_folder)
        self._queue = make_queue(self.folder_path, self._ready, self._poke.emit)
        self._online = settings.value("internet_enabled")
        settings.changed.connect(self._on_settings)
        for job in self._queue.pending_adds():  # finished just before the app closed
            self._ready(job)
        self._refresh()

    def folder_path(self) -> Path:
        chosen = self._settings.value("download_folder")
        return Path(chosen) if chosen else self._default

    @Slot()
    def _on_settings(self) -> None:
        online = self._settings.value("internet_enabled")
        if online and not self._online:
            self._queue.wake()
        self._online = online
        self.changed.emit()  # the folder may have changed

    @Slot()
    def _refresh(self) -> None:
        self._jobs = self._queue.jobs()
        self.changed.emit()

    # -- a finished file goes into the library ----------------------------------------
    def _ready(self, job: Job) -> None:
        """On the download thread: read the pages there, add the comic on the UI thread."""
        comic, error = None, ""
        try:
            source = open_source(job.path)
            try:
                comic = self._importer.scan(source).comic
            finally:
                source.close()
        except RiftPanelError as problem:
            error = str(problem)
        except Exception:
            log.exception("A downloaded comic could not be read")
            error = "The downloaded comic could not be read."
        try:
            self._scanned.emit(job.id, comic, error)
        except RuntimeError:
            pass  # the app is closing; it is added next time

    @Slot(str, object, str)
    def _on_scanned(self, job_id: str, comic, error: str) -> None:
        comic_id = 0
        if comic is not None:
            try:
                comic_id = self._library.add(comic)
            except DuplicateComicError:
                comic_id = self._library.find_by_source(comic.source_location) or 0
            except RiftPanelError as problem:
                error = str(problem)
        self._queue.added(job_id, comic_id, error if not comic_id else "")
        if comic_id:
            job = next((j for j in self._queue.jobs() if j.id == job_id), None)
            if job is not None:
                self.on_added(job, comic_id)
        if comic_id:
            self._shelf.refresh()

    # -- what QML calls -----------------------------------------------------------------
    @Slot(str, str, str)
    def add(self, key: str, title: str, language: str, secret: str = "") -> None:
        self._queue.add(key, title, language, secret)

    @Slot(str)
    def pause(self, job_id: str) -> None:
        self._queue.pause(job_id)

    @Slot(str)
    def resume(self, job_id: str) -> None:
        self._queue.resume(job_id)

    @Slot(str)
    def cancel(self, job_id: str) -> None:
        self._queue.cancel(job_id)

    @Slot()
    def clearFinished(self) -> None:  # noqa: N802
        self._queue.clear_finished()

    @Slot(QUrl)
    def chooseFolder(self, url: QUrl) -> None:  # noqa: N802
        if not url.isLocalFile():
            return
        folder = Path(url.toLocalFile())

        def check() -> None:  # a sleeping network drive can take a minute: never on the UI thread
            try:
                folder.mkdir(parents=True, exist_ok=True)
                probe = folder / ".riftpanel-test"
                probe.write_bytes(b"")
                probe.unlink()
                usable = True
            except OSError:
                usable = False
            try:
                self._checked.emit(str(folder), usable)
            except RuntimeError:
                pass  # the app is closing

        threading.Thread(target=check, name="check-folder", daemon=True).start()

    @Slot(str, bool)
    def _on_checked(self, folder: str, usable: bool) -> None:
        if usable:
            self._settings.set_value("download_folder", folder)
        else:
            self._shelf.notify("RiftPanel can't save comics in that folder. Is the drive connected? Please choose another.")

    @Slot()
    def useDefaultFolder(self) -> None:  # noqa: N802
        self._settings.set_value("download_folder", "")

    @Slot()
    def openFolder(self) -> None:  # noqa: N802
        folder = self.folder_path()

        def make() -> None:
            try:
                folder.mkdir(parents=True, exist_ok=True)
            except OSError:
                pass  # Explorer says so itself
            try:
                self._made.emit(str(folder))
            except RuntimeError:
                pass

        threading.Thread(target=make, name="make-folder", daemon=True).start()

    @Slot(str)
    def _show_folder(self, folder: str) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    def jobs(self) -> list[Job]:
        return self._queue.jobs()

    def shutdown(self) -> None:
        self._queue.shutdown()

    def _items(self) -> list[dict]:
        return [
            {"id": j.id, "key": j.key, "title": j.title, "state": j.state, "share": j.share, "what": j.what,
             "error": j.error, "comicId": j.comic_id, "language": j.language}
            for j in reversed(self._jobs)
        ]

    def _by_key(self) -> dict:
        found: dict = {}
        for j in self._jobs:  # the newest wins
            found[f"{j.key}|{j.language}"] = {"state": j.state, "share": j.share, "comicId": j.comic_id, "id": j.id}
        return found

    items = Property("QVariantList", _items, notify=changed)
    byKey = Property("QVariantMap", _by_key, notify=changed)
    active = Property(int, lambda self: sum(j.state in ACTIVE_STATES for j in self._jobs), notify=changed)
    finished = Property(int, lambda self: sum(j.state == DONE for j in self._jobs), notify=changed)
    folder = Property(str, lambda self: str(self.folder_path()), notify=changed)
    customFolder = Property(bool, lambda self: bool(self._settings.value("download_folder")), notify=changed)
