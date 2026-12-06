"""Progress sync: the reading place of comics from the user's Komga and Kavita servers,
sent back to the server, and brought over when the server is further on."""

from __future__ import annotations

import logging
import queue
import threading
import time

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from ...core.application.services.download_queue import DONE, Job
from ...core.application.services.download_sources import server_address
from ...core.application.services.library_service import LibraryService
from ...core.application.services.server_service import ServerService
from ...core.application.services.sync_service import SyncService
from ...core.domain.exceptions import RiftPanelError
from ...core.domain.network import InternetOffError, RequestCancelledError
from ...core.domain.sync import Place, ServerBook, further, server_book
from .downloads_viewmodel import DownloadsViewModel
from .library_viewmodel import LibraryViewModel
from .settings_viewmodel import SettingsViewModel

log = logging.getLogger(__name__)
QUIET = 3000  # ms after the last page turn before the place is sent
ASK_AGAIN = 60.0  # seconds before asking a server about the same comic again


class SyncViewModel(QObject):
    changed = Signal()
    _fetched = Signal(int, object, str)  # comic id, Place or None, server name
    _problem = Signal(str)

    def __init__(self, service: SyncService, servers: ServerService, library: LibraryService,
                 shelf: LibraryViewModel, downloads: DownloadsViewModel, settings: SettingsViewModel,
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._service, self._servers, self._library, self._shelf = service, servers, library, shelf
        self._settings = settings
        self._note = ""
        self._known: dict[int, Place] = {}  # the place each server last heard, or told us
        self._asked: dict[int, float] = {}
        self._dirty: set[int] = set()
        self._tasks: queue.Queue = queue.Queue()
        self._stop = threading.Event()
        self._fetched.connect(self._on_fetched)
        self._problem.connect(self._on_problem)
        self._quiet = QTimer(self, singleShot=True, interval=QUIET)
        self._quiet.timeout.connect(self.flush)
        shelf.placeSaved.connect(self._on_place)
        shelf.selectionChanged.connect(self._on_selected)
        shelf.readerClosed.connect(self.flush)
        downloads.on_added = self.link
        self._worker = threading.Thread(target=self._work, name="progress-sync", daemon=True)
        self._worker.start()
        for job in downloads.jobs():  # comics downloaded before RiftPanel shared progress
            if job.state == DONE and job.comic_id:
                self.link(job, job.comic_id, quietly=True)

    def _on(self) -> bool:
        return bool(self._settings.value("sync_progress")) and bool(self._settings.value("internet_enabled"))

    # -- which comics came from a server --------------------------------------------------
    def link(self, job: Job, comic_id: int, quietly: bool = False) -> None:
        found = server_address(job)
        book = server_book(*found) if found else None
        if book is None:
            return
        try:
            if quietly and self._library.server_book(comic_id) == book:
                return
            self._library.link_server_book(comic_id, book)
        except RiftPanelError:
            log.info("A downloaded comic could not be linked to its server")

    # -- sending the place ---------------------------------------------------------------------
    @Slot(int)
    def _on_place(self, comic_id: int) -> None:
        self._dirty.add(comic_id)
        self._quiet.start()

    @Slot()
    def flush(self) -> None:
        """Send the places that changed. Called a moment after reading stops, and on closing a comic."""
        self._quiet.stop()
        dirty, self._dirty = self._dirty, set()
        if not self._on():
            return
        for comic_id in dirty:
            try:
                book = self._library.server_book(comic_id)
                if book is None:
                    continue
                place, pages = self._library.place(comic_id)
            except RiftPanelError:
                continue
            if self._known.get(comic_id) != place:
                self._known[comic_id] = place
                self._tasks.put(("send", comic_id, book, place, pages))

    # -- bringing the place over -----------------------------------------------------------------
    @Slot()
    def _on_selected(self) -> None:
        comic_id = self._shelf.property("selectedId")
        if not comic_id or not self._on() or time.monotonic() - self._asked.get(comic_id, -ASK_AGAIN) < ASK_AGAIN:
            return
        try:
            book = self._library.server_book(comic_id)
            if book is None:
                return
            _, pages = self._library.place(comic_id)
        except RiftPanelError:
            return
        self._asked[comic_id] = time.monotonic()
        self._tasks.put(("fetch", comic_id, book, None, pages))

    @Slot(int, object, str)
    def _on_fetched(self, comic_id: int, theirs: Place | None, server: str) -> None:
        if theirs is None:
            return
        try:
            ours, pages = self._library.place(comic_id)
        except RiftPanelError:
            return
        self._known[comic_id] = theirs
        if not further(theirs, ours) or comic_id in self._dirty:
            return
        try:
            self._library.move_to(comic_id, theirs)
        except RiftPanelError:
            return
        self._note = f"Brought over your place from {server}."
        self._shelf.refresh()
        where = "finished" if theirs.done else f"page {theirs.page + 1} of {pages}"
        self._shelf.notify(f"{server} says you got further: {where}. RiftPanel will carry on from there.")
        self.changed.emit()

    @Slot(str)
    def _on_problem(self, message: str) -> None:
        self._note = message
        self.changed.emit()

    # -- the work, on its own thread ----------------------------------------------------------------
    def _work(self) -> None:
        while not self._stop.is_set():
            try:
                task = self._tasks.get(timeout=0.5)
            except queue.Empty:
                continue
            if task is None:
                return
            kind, comic_id, book, place, pages = task
            self._do(kind, comic_id, book, place, pages)

    def _do(self, kind: str, comic_id: int, book: ServerBook, place: Place | None, pages: int) -> None:
        name = next((s.name for s in self._servers.servers() if s.id == book.server_id), "Your server")
        try:
            if kind == "send":
                self._service.send(book, place, pages, self._stop.is_set)
                self._emit(self._problem, f"Your place is shared with {name}.")
            else:
                self._emit(self._fetched, comic_id, self._service.fetch(book, pages, self._stop.is_set), name)
        except (InternetOffError, RequestCancelledError):
            pass
        except RiftPanelError as error:
            log.info("Progress sync with %s: %s", book.kind, error)
            self._emit(self._problem, f"Couldn't share progress with {name}: {error}")
        except Exception:
            log.exception("Progress sync failed")

    def _emit(self, signal, *values) -> None:
        try:
            if not self._stop.is_set():
                signal.emit(*values)
        except RuntimeError:
            pass  # the app is closing

    def shutdown(self) -> None:
        self.flush()  # the last place goes out if it can, while the network is still up
        deadline = time.monotonic() + 3
        while not self._tasks.empty() and time.monotonic() < deadline:
            time.sleep(0.05)
        self._stop.set()
        self._tasks.put(None)
        self._quiet.stop()

    note = Property(str, lambda self: self._note, notify=changed)
