"""The user's own comic servers (Komga, Kavita, Calibre and other OPDS catalogs)."""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

from ...domain.discover import safe_file_name
from ...domain.exceptions import RiftPanelError
from ...domain.network import Service, ServiceUnavailableError, own_server
from ...domain.opds import Feed, FeedError, parse_feed, search_template
from ...infrastructure.secrets.secret_store import SecretStore
from .internet_service import InternetService

log = logging.getLogger(__name__)
Cancelled = Callable[[], bool]


@dataclass(frozen=True, slots=True)
class Server:
    id: str
    name: str
    host: str
    folder: str = ""  # the folder this server watches, for sending comics to it


class ServerService:
    """Server names are kept in ``servers.json``; addresses and passwords only in the
    Windows-locked key store, because an address can hold a key (Kavita's does)."""

    def __init__(self, internet: InternetService, secrets: SecretStore, store: Path) -> None:
        self._internet, self._secrets, self._store = internet, secrets, store
        self._lock = threading.Lock()
        self._searches: dict[str, str] = {}

    # -- the list ---------------------------------------------------------------------
    def servers(self) -> list[Server]:
        try:
            rows = json.loads(self._store.read_text("utf-8"))
        except (OSError, ValueError):
            return []
        found = []
        for row in rows if isinstance(rows, list) else []:
            if isinstance(row, dict) and isinstance(row.get("id"), str) and isinstance(row.get("name"), str):
                found.append(Server(row["id"], row["name"], str(row.get("host", "")), str(row.get("folder", ""))))
        return found

    def _write(self, servers: list[Server]) -> None:
        try:
            self._store.parent.mkdir(parents=True, exist_ok=True)
            partial = self._store.with_suffix(".tmp")
            partial.write_text(json.dumps([{"id": s.id, "name": s.name, "host": s.host, "folder": s.folder} for s in servers]), "utf-8")
            os.replace(partial, self._store)
        except OSError as error:
            raise RiftPanelError("The server list could not be saved.") from error

    def _secret(self, server_id: str) -> dict[str, str]:
        raw = self._secrets.get(f"server-{server_id}")
        try:
            data = json.loads(raw or "")
            return {k: str(data.get(k, "")) for k in ("url", "user", "password")}
        except (ValueError, AttributeError) as error:
            raise RiftPanelError("This server's details could not be unlocked. Please add it again.") from error

    def _service(self, server_id: str) -> tuple[Service, dict[str, str], dict[str, str]]:
        secret = self._secret(server_id)
        name = next((s.name for s in self.servers() if s.id == server_id), "Your server")
        service = own_server(f"server-{server_id}", name, secret["url"])
        headers = {}
        if secret["user"] or secret["password"]:
            pair = f"{secret['user']}:{secret['password']}".encode()
            headers["Authorization"] = "Basic " + base64.b64encode(pair).decode("ascii")
        return service, secret, headers

    def access(self, server_id: str) -> tuple[Service, str, dict[str, str]]:
        """What talking to a server takes: who it is, its catalog address and the sign-in headers."""
        service, secret, headers = self._service(server_id)
        return service, secret["url"], headers

    def add(self, name: str, url: str, user: str, password: str, cancelled: Cancelled = lambda: False) -> Server:
        """Check the server answers like a catalog, then remember it."""
        url, user = url.strip(), user.strip()
        service = own_server("server-new", name.strip() or "Your server", url)
        if len(user) > 200 or len(password) > 500 or ":" in user:
            raise RiftPanelError("That user name or password can't be used.")
        headers = {}
        if user or password:
            headers["Authorization"] = "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode("ascii")
        self._feed(service, url, headers, cancelled)  # raises when it isn't a catalog
        server = Server(uuid.uuid4().hex[:10], (name.strip() or service.hosts[0])[:60], service.hosts[0])
        with self._lock:
            self._secrets.put(f"server-{server.id}", json.dumps({"url": url, "user": user, "password": password}))
            self._write([*self.servers(), server])
        return server

    def set_folder(self, server_id: str, folder: str) -> None:
        """Remember the folder the server watches. Empty forgets it."""
        with self._lock:
            self._write([Server(s.id, s.name, s.host, folder if s.id == server_id else s.folder) for s in self.servers()])

    def remove(self, server_id: str) -> None:
        with self._lock:
            self._write([s for s in self.servers() if s.id != server_id])
            self._secrets.remove(f"server-{server_id}")
            self._searches.pop(server_id, None)

    # -- reading catalogs ---------------------------------------------------------------
    def _feed(self, service: Service, url: str, headers: dict[str, str], cancelled: Cancelled) -> Feed:
        try:
            data = self._internet.picture(service, url, cancelled, headers)
            return parse_feed(data, url)
        except FeedError as error:
            raise ServiceUnavailableError(f"{service.name} didn't send a comic catalog. Check the address.", 400) from error
        except ServiceUnavailableError as error:
            if error.status == 401:
                raise ServiceUnavailableError(f"{service.name} didn't accept that user name and password.", 401) from error
            raise

    def open(self, server_id: str, url: str = "", cancelled: Cancelled = lambda: False) -> Feed:
        service, secret, headers = self._service(server_id)
        return self._feed(service, url or secret["url"], headers, cancelled)

    def search(self, server_id: str, words: str, search_link: str, cancelled: Cancelled = lambda: False) -> Feed:
        words = " ".join(words.split())[:200]
        if not words:
            raise RiftPanelError("Type something to search for.")
        if not search_link:
            raise RiftPanelError("This server can't be searched.")
        service, _, headers = self._service(server_id)
        template = search_link if "{searchTerms}" in search_link else self._searches.get(server_id, "")
        if not template:
            try:
                template = search_template(self._internet.picture(service, search_link, cancelled, headers), search_link)
            except FeedError as error:
                raise RiftPanelError("This server's search couldn't be read.") from error
            if not template:
                raise RiftPanelError("This server can't be searched.")
            self._searches[server_id] = template
        return self._feed(service, template.replace("{searchTerms}", quote(words)), headers, cancelled)

    def cover(self, server_id: str, url: str, cancelled: Cancelled = lambda: False) -> bytes:
        service, _, headers = self._service(server_id)
        return self._internet.picture(service, url, cancelled, headers)

    # -- bringing a book home ----------------------------------------------------------------
    def fetch(self, server_id: str, url: str, title: str, size: int, cancelled: Cancelled,
              progress: Callable[[float, str], None], staging: Path, folder: Path) -> Path:
        service, _, headers = self._service(server_id)
        name = safe_file_name(title) or "Comic"
        target = folder / f"{name}.cbz"
        if target.exists():  # a different book with the same name gets its own file
            target = folder / f"{name} ({hashlib.sha1(url.encode()).hexdigest()[:6]}).cbz"
            if target.exists():
                return target
        folder.mkdir(parents=True, exist_ok=True)
        staging.mkdir(parents=True, exist_ok=True)
        part = staging / "book.cbz"
        self._internet.download(service, url, part, size, "", cancelled,
                                lambda done, total: progress(done / total if total else 0.0, "Downloading"),
                                resume=True, headers=headers)
        os.replace(part, target)
        return target
