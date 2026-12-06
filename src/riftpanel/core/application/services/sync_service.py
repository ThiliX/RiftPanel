"""Shares the reading place of comics downloaded from the user's own Komga and Kavita servers.

Only ever talks to the server the comic came from, at that server's own address, with the
sign-in the user gave for it. Nothing else is sent: the book, the page and whether it's finished."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from urllib.parse import quote

from ...domain.exceptions import RiftPanelError
from ...domain.network import ServiceUnavailableError
from ...domain.sync import KAVITA, KOMGA, Place, ServerBook, kavita_key
from .internet_service import InternetService
from .server_service import ServerService

log = logging.getLogger(__name__)
Cancelled = Callable[[], bool]
PLUGIN = "RiftPanel"


class SyncService:
    def __init__(self, servers: ServerService, internet: InternetService) -> None:
        self._servers, self._internet = servers, internet
        self._lock = threading.Lock()
        self._tokens: dict[str, str] = {}  # Kavita sign-ins, kept in memory only
        self._libraries: dict[tuple[str, int], int] = {}  # Kavita series -> its library

    # -- sending -------------------------------------------------------------------------
    def send(self, book: ServerBook, place: Place, pages: int, cancelled: Cancelled = lambda: False) -> None:
        """Tell the server where the reader is."""
        if book.kind == KOMGA:
            body = {"completed": True} if place.done else {"page": max(1, min(place.page + 1, pages or place.page + 1))}
            service, headers = self._komga(book)
            self._internet.send(service, f"{book.base}/api/v1/books/{quote(book.book)}/read-progress", "PATCH",
                                body, cancelled, headers)
        elif book.kind == KAVITA:
            series, volume, chapter = book.kavita_ids
            page = pages if place.done else place.page  # Kavita counts a chapter read at its page count
            self._kavita(book, cancelled, lambda service, headers: self._internet.send(
                service, f"{book.base}/api/Reader/progress", "POST",
                {"volumeId": volume, "chapterId": chapter, "pageNum": max(0, page), "seriesId": series,
                 "libraryId": self._library(book, service, headers, cancelled)},
                cancelled, headers))
        else:
            raise RiftPanelError("RiftPanel can't share progress with this server.")

    # -- reading -------------------------------------------------------------------------
    def fetch(self, book: ServerBook, pages: int, cancelled: Cancelled = lambda: False) -> Place | None:
        """Where the server says the reader is, or None when the book hasn't been started there."""
        if book.kind == KOMGA:
            service, headers = self._komga(book)
            found = self._internet.json(service, f"{book.base}/api/v1/books/{quote(book.book)}", cancelled, headers)
            progress = found.get("readProgress") if isinstance(found, dict) else None
            if not isinstance(progress, dict):
                return None
            done = progress.get("completed") is True
            page = _number(progress.get("page"), 1) - 1
            return Place(max(0, min(page, pages - 1)) if pages else max(0, page), done)
        if book.kind == KAVITA:
            _, _, chapter = book.kavita_ids
            found = self._kavita(book, cancelled, lambda service, headers: self._internet.json(
                service, f"{book.base}/api/Reader/get-progress?chapterId={chapter}", cancelled, headers))
            if not isinstance(found, dict):
                return None
            page = _number(found.get("pageNum"), 0)
            if page <= 0:
                return None
            done = bool(pages) and page >= pages
            return Place(max(0, min(page, pages - 1)) if pages else page, done)
        return None

    # -- signing in ------------------------------------------------------------------------
    def _komga(self, book: ServerBook):
        service, _, headers = self._servers.access(book.server_id)
        return service, headers

    def _kavita(self, book: ServerBook, cancelled: Cancelled, call):
        """Kavita trades the key in the catalog's address for a sign-in that lasts a while."""
        service, catalog, headers = self._servers.access(book.server_id)
        for attempt in range(2):
            token = self._token(book, service, catalog, cancelled, fresh=attempt > 0)
            try:
                return call(service, {**headers, "Authorization": f"Bearer {token}"})
            except ServiceUnavailableError as error:
                if error.status != 401 or attempt:
                    raise
        return None

    def _token(self, book: ServerBook, service, catalog: str, cancelled: Cancelled, fresh: bool) -> str:
        with self._lock:
            token = self._tokens.get(book.server_id, "")
        if token and not fresh:
            return token
        key = kavita_key(catalog)
        if not key:
            raise RiftPanelError("This server's address has no key, so its progress can't be shared.")
        found = self._internet.send(
            service, f"{book.base}/api/Plugin/authenticate?apiKey={quote(key, safe='')}&pluginName={PLUGIN}",
            "POST", {}, cancelled)
        token = found.get("token", "") if isinstance(found, dict) else ""
        if not isinstance(token, str) or not token or len(token) > 8000:
            raise ServiceUnavailableError(f"{service.name} didn't sign RiftPanel in.", 401)
        with self._lock:
            self._tokens[book.server_id] = token
        return token

    def _library(self, book: ServerBook, service, headers, cancelled: Cancelled) -> int:
        series, _, _ = book.kavita_ids
        with self._lock:
            known = self._libraries.get((book.server_id, series))
        if known is not None:
            return known
        found = self._internet.json(service, f"{book.base}/api/Series/{series}", cancelled, headers)
        library = _number(found.get("libraryId") if isinstance(found, dict) else None, 0)
        if library <= 0:
            raise ServiceUnavailableError(f"{service.name} no longer has this series.", 404)
        with self._lock:
            self._libraries[(book.server_id, series)] = library
        return library

    def forget(self, server_id: str) -> None:
        with self._lock:
            self._tokens.pop(server_id, None)
            self._libraries = {k: v for k, v in self._libraries.items() if k[0] != server_id}


def _number(value, default: int) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else default


__all__ = ["SyncService"]
