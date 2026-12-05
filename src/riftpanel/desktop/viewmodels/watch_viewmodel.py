"""Watch folders in Settings: the folders, a check now and then, and new comics added to the library."""

from __future__ import annotations

import logging
import threading
from pathlib import Path

from PySide6.QtCore import Property, QFileSystemWatcher, QObject, QTimer, QUrl, Signal, Slot

from ...core.application.services.import_service import ImportService
from ...core.application.services.library_service import LibraryService
from ...core.application.services.watch_service import Found, WatchService, known_places
from ...core.domain.exceptions import DuplicateComicError, RiftPanelError
from ...core.infrastructure.sources.factory import open_source
from .library_viewmodel import LibraryViewModel

log = logging.getLogger(__name__)
EVERY = 5 * 60 * 1000  # a check every five minutes, in case Windows missed a change
SETTLE = 20 * 1000  # after a change, wait for copying to finish


class WatchViewModel(QObject):
    changed = Signal()
    _scanned = Signal(object, object, str)  # Found, comic, problem
    _finished = Signal()

    def __init__(self, service: WatchService, importer: ImportService, library: LibraryService,
                 shelf: LibraryViewModel, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._service, self._importer, self._library, self._shelf = service, importer, library, shelf
        self._checking = False
        self._again = False
        self._added = 0
        self._note = ""
        self._stop = threading.Event()
        self._scanned.connect(self._on_scanned)
        self._finished.connect(self._on_finished)
        self._watcher: QFileSystemWatcher | None = None  # made only when there is a folder to watch
        self._settle = QTimer(self, singleShot=True, interval=SETTLE)
        self._settle.timeout.connect(self.checkNow)
        self._every = QTimer(self, interval=EVERY)
        self._every.timeout.connect(self.checkNow)
        self._every.start()
        self._watch()
        # The first check, once the app has settled after starting. A timer the view model owns,
        # so it can never fire after the view model is gone.
        self._first = QTimer(self, singleShot=True, interval=4000)
        self._first.timeout.connect(self.checkNow)
        self._first.start()

    def _watch(self) -> None:
        """Windows tells RiftPanel when something changes at the top of each watched folder;
        folders deeper down are covered by the regular check."""
        folders = [f for f in self._service.folders() if Path(f).is_dir()]
        if self._watcher is None:
            if not folders:
                return
            self._watcher = QFileSystemWatcher(self)
            self._watcher.directoryChanged.connect(self._soon)
        old = self._watcher.directories()
        if old:
            self._watcher.removePaths(old)
        if folders:
            self._watcher.addPaths(folders)

    @Slot(str)
    def _soon(self, _folder: str = "") -> None:
        self._settle.start()

    # -- what QML calls ------------------------------------------------------------------
    @Slot(QUrl)
    def addFolder(self, url: QUrl) -> None:  # noqa: N802
        if not url.isLocalFile():
            return
        try:
            self._service.add_folder(Path(url.toLocalFile()))
            self._note = ""
        except RiftPanelError as error:
            self._note = str(error)
        self._watch()
        self.changed.emit()
        self.checkNow()

    @Slot(str)
    def removeFolder(self, folder: str) -> None:  # noqa: N802
        self._service.remove_folder(folder)
        self._watch()
        self.changed.emit()

    @Slot()
    def checkNow(self) -> None:  # noqa: N802
        if self._checking:
            self._again = True  # one more check once this one ends
            return
        if not self._service.folders():
            return
        self._checking, self._again, self._added = True, False, 0
        self._note = "Looking for new comics…"
        self.changed.emit()
        known = known_places(s.source_location for s in self._library.summaries())  # here, on the database's thread
        threading.Thread(target=self._check, args=(known,), name="watch-folders", daemon=True).start()

    # -- the check, on its own thread ---------------------------------------------------------
    def _check(self, known) -> None:
        try:
            for item in self._service.find_new(known, self._stop.is_set):
                if self._stop.is_set():
                    return
                comic, problem = None, ""
                try:
                    source = open_source(item.path)
                    try:
                        comic = self._importer.scan(source).comic
                    finally:
                        source.close()
                except RiftPanelError as error:
                    problem = str(error)
                except Exception:
                    log.exception("A comic in a watched folder could not be read")
                    problem = "This comic could not be read."
                self._emit(self._scanned, item, comic, problem)
        except Exception:
            log.exception("Watch folder check failed")
        finally:
            self._emit(self._finished)

    def _emit(self, signal, *values) -> None:
        try:
            if not self._stop.is_set():
                signal.emit(*values)
        except RuntimeError:
            pass  # the app is closing

    @Slot(object, object, str)
    def _on_scanned(self, item: Found, comic, problem: str) -> None:
        if comic is not None:
            try:
                self._library.add(comic)
                self._added += 1
            except DuplicateComicError:
                pass
            except RiftPanelError as error:
                problem = str(error)
        if problem:
            log.info("Watch folders: %s was not added", item.path.name)
        self._service.remember(item)  # dealt with, either way

    @Slot()
    def _on_finished(self) -> None:
        self._checking = False
        if self._added:
            self._shelf.refresh()
            words = "1 new comic" if self._added == 1 else f"{self._added} new comics"
            self._note = f"Added {words} from your watched folders."
            self._shelf.notify(self._note)
        else:
            self._note = "Up to date." if self._service.folders() else ""
        self.changed.emit()
        if self._again:
            self.checkNow()

    def shutdown(self) -> None:
        self._stop.set()
        if self._watcher is not None:  # stop Windows' change notices before the app goes away
            self._watcher.directoryChanged.disconnect()
            paths = self._watcher.directories()
            if paths:
                self._watcher.removePaths(paths)
        self._first.stop()
        self._every.stop()
        self._settle.stop()

    folders = Property("QVariantList", lambda self: self._service.folders(), notify=changed)
    checking = Property(bool, lambda self: self._checking, notify=changed)
    note = Property(str, lambda self: self._note, notify=changed)
