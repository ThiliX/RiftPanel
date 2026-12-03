"""Scans new comics (or reopens saved ones) for organizing, then saves the result."""

from __future__ import annotations

import logging
import threading
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot

from ...core.application.ports.page_source import PageSource
from ...core.application.services.import_service import ImportService
from ...core.application.services.library_service import LibraryService
from ...core.domain.exceptions import ImportCancelledError, RiftPanelError
from ...core.domain.models import Comic, ImportProposal
from ...core.infrastructure.imaging.page_loader import PageLoader
from ...core.infrastructure.sources.factory import open_source
from .organizer_viewmodel import OrganizerViewModel

log = logging.getLogger(__name__)


class ImportViewModel(QObject):
    stateChanged = Signal()
    progressChanged = Signal()
    saved = Signal(int, bool)  # comic id, read it now
    duplicateFound = Signal(int)

    # Worker thread -> UI thread. The first argument identifies the scan.
    _progressed = Signal(int, int, int)
    _succeeded = Signal(int, object, object)
    _failed = Signal(int, str)

    def __init__(
        self,
        service: ImportService,
        library: LibraryService,
        loader: PageLoader,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._library = library
        self._editing_id = 0
        self._service = service
        self._loader = loader
        self._state = "idle"
        self._error = ""
        self._done = self._total = 0
        self._scan_id = 0
        self._cancel = threading.Event()
        self._proposal: ImportProposal | None = None
        self._session = 0
        self._organizer = OrganizerViewModel(self)
        self._progressed.connect(self._on_progress)
        self._succeeded.connect(self._on_success)
        self._failed.connect(self._on_failure)

    # -- state ---------------------------------------------------------------
    def _set_state(self, state: str, error: str = "") -> None:
        self._state, self._error = state, error
        self.stateChanged.emit()

    @property
    def _comic(self) -> Comic | None:
        return self._proposal.comic if self._proposal else None

    state = Property(str, lambda self: self._state, notify=stateChanged)
    error = Property(str, lambda self: self._error, notify=stateChanged)
    editing = Property(bool, lambda self: self._editing_id > 0, notify=stateChanged)
    done = Property(int, lambda self: self._done, notify=progressChanged)
    total = Property(int, lambda self: self._total, notify=progressChanged)
    session = Property(int, lambda self: self._session, notify=stateChanged)
    organizer = Property(QObject, lambda self: self._organizer, constant=True)
    title = Property(str, lambda self: self._comic.title if self._comic else "", notify=stateChanged)
    orderNotes = Property(
        "QStringList",
        lambda self: list(self._proposal.order_notes) if self._proposal else [],
        notify=stateChanged,
    )
    skipped = Property(
        "QStringList",
        lambda self: [f"{s.locator}: {s.reason}" for s in self._proposal.skipped] if self._proposal else [],
        notify=stateChanged,
    )

    # -- actions -------------------------------------------------------------
    @Slot(QUrl)
    def openUrl(self, url: QUrl) -> None:  # noqa: N802
        if url.isLocalFile():
            self.open_path(url.toLocalFile())
        else:
            self._set_state("error", "RiftPanel can only open files on this computer.")

    def open_path(self, path: str) -> None:
        self.cancel()
        try:
            existing = self._library.find_by_source(str(Path(path).resolve()))
        except (RiftPanelError, OSError) as error:
            self._set_state("error", str(error))
            return
        if existing is not None:
            self.duplicateFound.emit(existing)
            return
        self._start(Path(path), None)

    @Slot(int)
    def edit(self, comic_id: int) -> None:
        """Reopen a saved comic in the organizer."""
        self.cancel()
        try:
            comic = self._library.get(comic_id)
        except RiftPanelError as error:
            self._set_state("error", str(error))
            return
        self._editing_id = comic_id
        self._start(Path(comic.source_location), comic)

    def _start(self, path: Path, saved: Comic | None) -> None:
        self._cancel = threading.Event()
        self._done = self._total = 0
        self.progressChanged.emit()
        self._set_state("scanning")
        threading.Thread(
            target=self._scan, args=(self._scan_id, path, self._cancel, saved), name="scan", daemon=True
        ).start()

    @Slot()
    def cancel(self) -> None:
        """Abandon a scan or a finished proposal."""
        self._cancel.set()
        self._scan_id += 1
        if self._session:
            self._loader.close(self._session)
        self._session = 0
        self._proposal = None
        self._editing_id = 0
        self._set_state("idle")

    @Slot(bool)
    def save(self, read: bool) -> None:
        """Keep the organized comic. On failure the organizer stays open with all edits."""
        if self._proposal is None:
            return
        comic = self._service.confirm(
            self._proposal.comic, self._organizer.arrangement, self._organizer.details
        )
        try:
            if self._editing_id:
                comic_id = self._editing_id
                self._library.update(comic_id, comic)
            else:
                comic_id = self._library.add(comic)
        except RiftPanelError as error:
            self._set_state("review", str(error))
            return
        self.cancel()
        self.saved.emit(comic_id, read)

    # -- worker thread ---------------------------------------------------------
    def _scan(self, scan_id: int, path: Path, cancel: threading.Event, saved: Comic | None) -> None:
        source: PageSource | None = None
        try:
            source = open_source(path)
            if saved is not None:
                source.list_entries()  # prepares archives for page reads
                proposal = ImportProposal(saved)
            else:
                proposal = self._service.scan(
                    source, lambda done, total: self._progressed.emit(scan_id, done, total), cancel.is_set
                )
            self._succeeded.emit(scan_id, proposal, source)
            return
        except ImportCancelledError:
            pass
        except RiftPanelError as error:
            self._failed.emit(scan_id, str(error))
        except Exception:
            log.exception("Scan failed: %s", path)
            self._failed.emit(scan_id, "Something went wrong while reading this comic.")
        if source is not None:
            source.close()

    # -- back on the UI thread ---------------------------------------------------
    @Slot(int, int, int)
    def _on_progress(self, scan_id: int, done: int, total: int) -> None:
        if scan_id == self._scan_id:
            self._done, self._total = done, total
            self.progressChanged.emit()

    @Slot(int, object, object)
    def _on_success(self, scan_id: int, proposal: ImportProposal, source: PageSource) -> None:
        if scan_id != self._scan_id:
            source.close()
            return
        self._proposal = proposal
        # The organizer refers to pages by automatic position, left-out ones included.
        everything = replace(proposal.comic, pages=proposal.comic.all_pages, excluded=())
        self._session = self._loader.open(everything, source)
        self._organizer.load(proposal.comic)
        self._set_state("review")

    @Slot(int, str)
    def _on_failure(self, scan_id: int, message: str) -> None:
        if scan_id == self._scan_id:
            self._editing_id = 0
            self._set_state("error", message)
