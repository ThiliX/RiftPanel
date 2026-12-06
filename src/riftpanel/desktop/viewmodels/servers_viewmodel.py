"""Browsing the user's own comic servers."""

from __future__ import annotations

import hashlib
import logging
import threading

from pathlib import Path

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot

from ...core.application.services.download_sources import locked_address, server_key
from ...core.application.services.library_service import LibraryService
from ...core.application.services.send_service import SendCancelledError, can_write, send_comic
from ...core.application.services.server_service import ServerService
from ...core.infrastructure.sources.factory import open_source
from ...core.domain.exceptions import RiftPanelError
from ...core.domain.network import InternetOffError, RequestCancelledError
from ...core.domain.opds import Entry, Feed
from ...core.infrastructure.cache.thumbnail_cache import ThumbnailDiskCache
from ...core.infrastructure.imaging.processor import DecodedImage, PillowImageProcessor
from .downloads_viewmodel import DownloadsViewModel

log = logging.getLogger(__name__)
_COVER = (360, 540)


class ServersViewModel(QObject):
    changed = Signal()
    added = Signal(str)  # the new server's id
    _done = Signal(int, str, object, str)  # job, kind, result, error
    _sent = Signal(str, str)  # message, error
    _moved = Signal(float)
    _checked = Signal(str, str, bool)  # server id, folder, usable

    def __init__(self, service: ServerService, downloads: DownloadsViewModel, processor: PillowImageProcessor,
                 thumbnails: ThumbnailDiskCache, library: LibraryService | None = None,
                 parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._service, self._downloads, self._processor, self._thumbnails = service, downloads, processor, thumbnails
        self._servers = service.servers()
        self._current = ""
        self._stack: list[tuple[str, Feed]] = []  # (address, list) for each level opened
        self._entries: list[Entry] = []
        self._state, self._error = "idle", ""
        self._adding, self._add_error = False, ""
        self._chosen = -1
        self._job = 0
        self._covers: dict[str, tuple[str, str]] = {}  # picture key -> (server, address)
        self._stop = threading.Event()
        self._done.connect(self._on_done)
        self._library = library
        self._sending: dict = {}  # state, share, message
        self._send_stop = threading.Event()
        self._sent.connect(self._on_sent)
        self._moved.connect(self._on_moved)
        self._checked.connect(self._on_checked)

    def _run(self, kind: str, work) -> None:
        self._job += 1
        job = self._job

        def body() -> None:
            result, error = None, ""
            try:
                result = work()
            except RequestCancelledError:
                return
            except RiftPanelError as problem:
                error = str(problem)
            except Exception:
                log.exception("Server request failed")
                error = "Something went wrong. Please try again."
            try:
                if not self._stop.is_set():
                    self._done.emit(job if kind != "add" else -1, kind, result, error)
            except RuntimeError:
                pass

        threading.Thread(target=body, name="server", daemon=True).start()

    @Slot(int, str, object, str)
    def _on_done(self, job: int, kind: str, result, error: str) -> None:
        if kind == "add":
            self._adding = False
            self._add_error = error
            if not error:
                self._servers = self._service.servers()
                self.added.emit(result.id)
            self.changed.emit()
            return
        if job != self._job:
            return
        if error:
            self._state, self._error = ("failed" if not self._stack else "ready"), error
        elif kind == "more":
            url, feed = self._stack[-1]
            self._stack[-1] = (url, Feed(feed.title, feed.entries + result.entries, result.next, feed.search, feed.up))
            self._entries = list(self._stack[-1][1].entries)
            self._state = "ready"
        else:
            url, feed = result
            if kind == "open-root":
                self._stack = []
            self._stack.append((url, feed))
            self._entries = list(feed.entries)
            self._state, self._error, self._chosen = "ready", "", -1
        self.changed.emit()

    # -- servers --------------------------------------------------------------------
    @Slot(str, str, str, str)
    def add(self, name: str, url: str, user: str, password: str) -> None:
        if self._adding:
            return
        self._adding, self._add_error = True, ""
        self.changed.emit()
        self._run("add", lambda: self._service.add(name, url, user, password, self._stop.is_set))

    @Slot(str)
    def remove(self, server_id: str) -> None:
        try:
            self._service.remove(server_id)
            if self._library is not None:
                self._library.forget_server(server_id)  # its comics stay, no longer linked to it
        except RiftPanelError as error:
            self._error = str(error)
        self._servers = self._service.servers()
        if self._current == server_id:
            self._current, self._stack, self._entries = "", [], []
        self.changed.emit()

    @Slot(str)
    def openServer(self, server_id: str) -> None:  # noqa: N802
        self._current, self._stack, self._entries, self._chosen = server_id, [], [], -1
        self._state, self._error = "loading", ""
        self.changed.emit()
        self._run("open-root", lambda: ("", self._service.open(server_id, "", self._stop.is_set)))

    @Slot(int)
    def openFolder(self, index: int) -> None:  # noqa: N802
        if not 0 <= index < len(self._entries) or not self._entries[index].folder:
            return
        url, server = self._entries[index].folder, self._current
        self._state = "loading"
        self.changed.emit()
        self._run("open", lambda: (url, self._service.open(server, url, self._stop.is_set)))

    @Slot()
    def back(self) -> None:
        self._job += 1
        if len(self._stack) > 1:
            self._stack.pop()
            self._entries, self._chosen = list(self._stack[-1][1].entries), -1
        self._state, self._error = "ready", ""
        self.changed.emit()

    @Slot(str)
    def search(self, words: str) -> None:
        if not self._stack:
            return
        link, server = self._stack[0][1].search, self._current
        self._state = "loading"
        self.changed.emit()
        self._run("open", lambda: ("search", self._service.search(server, words, link, self._stop.is_set)))

    @Slot()
    def more(self) -> None:
        if self._stack and self._stack[-1][1].next and self._state == "ready":
            url, server = self._stack[-1][1].next, self._current
            self._state = "loading"
            self.changed.emit()
            self._run("more", lambda: self._service.open(server, url, self._stop.is_set))

    @Slot(int)
    def choose(self, index: int) -> None:
        self._chosen = index if 0 <= index < len(self._entries) else -1
        self.changed.emit()

    @Slot()
    def download(self) -> None:
        entry = self._entry()
        if entry is None or entry.download is None or not entry.download.readable:
            return
        url = entry.download.url
        self._downloads.add(server_key(self._current, url, entry.download.size), entry.title, "", locked_address(url))

    def _entry(self) -> Entry | None:
        return self._entries[self._chosen] if 0 <= self._chosen < len(self._entries) else None

    # -- covers -------------------------------------------------------------------------
    def _cover_url(self, entry: Entry) -> str:
        if not entry.cover:
            return ""
        key = hashlib.sha1(f"{self._current}|{entry.cover}".encode()).hexdigest()[:20]
        self._covers[key] = (self._current, entry.cover)
        return f"image://riftpanel/server/{key}"

    def cover(self, key: str) -> DecodedImage:
        """Asked for by the picture provider on its own thread."""
        found = self._covers.get(key)
        if found is None:
            raise RiftPanelError("Unknown cover.")
        cache_key = f"server|{found[0]}|{found[1]}"
        cached = self._thumbnails.get(cache_key)
        if cached is not None:
            return cached
        image = self._processor.decode(self._service.cover(found[0], found[1], self._stop.is_set), *_COVER)
        self._thumbnails.put(cache_key, image)
        return image

    # -- sending a comic to a server's folder -----------------------------------------
    @Slot(str, QUrl)
    def setFolder(self, server_id: str, url: QUrl) -> None:  # noqa: N802
        if not url.isLocalFile():
            return
        folder = Path(url.toLocalFile())
        self._sending = {"state": "checking", "message": "Checking the folder…"}
        self.changed.emit()
        # A network drive that is asleep or gone can take a minute to answer: never on the UI thread.
        threading.Thread(target=lambda: self._emit_checked(server_id, folder), name="check-folder", daemon=True).start()

    def _emit_checked(self, server_id: str, folder: Path) -> None:
        usable = can_write(folder)
        try:
            self._checked.emit(server_id, str(folder), usable)
        except RuntimeError:
            pass  # the app is closing

    @Slot(str, str, bool)
    def _on_checked(self, server_id: str, folder: str, usable: bool) -> None:
        if not usable:
            self._sending = {"state": "failed", "message": "RiftPanel can't save files in that folder. Is the drive connected? Please choose another."}
        else:
            try:
                self._service.set_folder(server_id, folder)
                self._sending = {}
            except RiftPanelError as error:
                self._sending = {"state": "failed", "message": str(error)}
            self._servers = self._service.servers()
        self.changed.emit()

    @Slot(str, int)
    def send(self, server_id: str, comic_id: int) -> None:
        server = next((s for s in self._servers if s.id == server_id), None)
        if server is None or not server.folder or self._library is None or self._sending.get("state") == "sending":
            return
        try:
            comic = self._library.get(comic_id)
        except RiftPanelError as error:
            self._sending = {"state": "failed", "message": str(error)}
            self.changed.emit()
            return
        self._send_stop = stop = threading.Event()
        self._sending = {"state": "sending", "share": 0.0, "message": f"Sending to {server.name}…"}
        self.changed.emit()

        def work() -> None:
            message, error = "", ""
            try:
                path = send_comic(comic, Path(server.folder), open_source,
                                  lambda share: self._moved.emit(share), stop.is_set)
                message = f"Saved as {path.name} in {server.name}'s folder. It shows up there after the server's next scan."
            except SendCancelledError:
                message = "Sending was stopped. Nothing was left behind."
            except RiftPanelError as problem:
                error = str(problem)
            except Exception:
                log.exception("Sending failed")
                error = "Something went wrong while sending."
            try:
                self._sent.emit(message, error)
            except RuntimeError:
                pass

        threading.Thread(target=work, name="send", daemon=True).start()

    @Slot()
    def cancelSend(self) -> None:  # noqa: N802
        self._send_stop.set()

    @Slot()
    def clearSend(self) -> None:  # noqa: N802
        if self._sending.get("state") != "sending":
            self._sending = {}
            self.changed.emit()

    @Slot(float)
    def _on_moved(self, share: float) -> None:
        if self._sending.get("state") == "sending":
            self._sending["share"] = share
            self.changed.emit()

    @Slot(str, str)
    def _on_sent(self, message: str, error: str) -> None:
        self._sending = {"state": "failed" if error else "sent", "message": error or message}
        self.changed.emit()

    def shutdown(self) -> None:
        self._send_stop.set()
        self._stop.set()

    # -- for QML --------------------------------------------------------------------------
    def _cards(self) -> list[dict]:
        cards = []
        for index, e in enumerate(self._entries):
            d = e.download
            cards.append({
                "index": index, "title": e.title, "author": e.author, "folder": bool(e.folder),
                "cover": self._cover_url(e), "kind": d.kind if d else "", "readable": bool(d and d.readable),
            })
        return cards

    def _detail(self) -> dict:
        e = self._entry()
        if e is None:
            return {}
        d = e.download
        size = "" if not d or not d.size else f"{d.size / 1048576:.0f} MB" if d.size >= 1048576 else f"{max(1, d.size // 1024)} KB"
        return {
            "title": e.title, "author": e.author, "summary": e.summary, "cover": self._cover_url(e),
            "kind": d.kind if d else "", "readable": bool(d and d.readable),
            "facts": " · ".join(filter(None, [d.kind.upper() if d else "", size, f"{e.pages} pages" if e.pages else ""])),
            "key": server_key(self._current, d.url, d.size) + "|" if d else "",
        }

    def _server_list(self) -> list[dict]:
        return [{"id": s.id, "name": s.name, "host": s.host, "folder": s.folder} for s in self._servers]

    servers = Property("QVariantList", _server_list, notify=changed)
    current = Property(str, lambda self: self._current, notify=changed)
    currentName = Property(str, lambda self: next((s.name for s in self._servers if s.id == self._current), ""), notify=changed)
    state = Property(str, lambda self: self._state, notify=changed)
    error = Property(str, lambda self: self._error, notify=changed)
    title = Property(str, lambda self: self._stack[-1][1].title if self._stack else "", notify=changed)
    depth = Property(int, lambda self: len(self._stack), notify=changed)
    entries = Property("QVariantList", _cards, notify=changed)
    canSearch = Property(bool, lambda self: bool(self._stack and self._stack[0][1].search), notify=changed)
    hasMore = Property(bool, lambda self: bool(self._stack and self._stack[-1][1].next), notify=changed)
    detail = Property("QVariantMap", _detail, notify=changed)
    sending = Property("QVariantMap", lambda self: dict(self._sending), notify=changed)
    adding = Property(bool, lambda self: self._adding, notify=changed)
    addError = Property(str, lambda self: self._add_error, notify=changed)
