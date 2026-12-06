"""Tells the download queue where each download comes from: Discover, or one of the user's servers."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path

from ...domain.exceptions import RiftPanelError
from ...infrastructure.secrets.secret_store import protect, unprotect
from .discover_service import DiscoverService
from .server_service import ServerService

PREFIX = "srv|"


def server_key(server_id: str, url: str, size: int = 0) -> str:
    """Names a download from a server. Kavita puts its key in every address, so the
    address itself is never part of this name: only a fingerprint of it."""
    return f"{PREFIX}{server_id}|{size}|{hashlib.sha256(url.encode()).hexdigest()[:24]}"


def locked_address(url: str) -> str:
    """The address, locked to this Windows account, to keep with the download."""
    return protect(url)


def server_address(job) -> tuple[str, str] | None:
    """The server and the address a server download came from, or None for other downloads."""
    if not job.key.startswith(PREFIX):
        return None
    try:
        server_id, _, rest = job.key[len(PREFIX):].split("|", 2)
        return server_id, rest if rest.startswith(("http://", "https://")) else unprotect(job.secret)
    except (ValueError, RiftPanelError):
        return None


class DownloadSources:
    """Where the download queue gets each download from."""

    def __init__(self, discover: DiscoverService, servers: ServerService) -> None:
        self._discover, self._servers = discover, servers

    def fetch_job(self, job, cancelled: Callable[[], bool], progress, staging: Path, folder: Path) -> Path:
        if not job.key.startswith(PREFIX):
            listing = self._discover.listing(job.key, cancelled)
            return self._discover.fetch(listing, job.language, cancelled, progress, staging, folder)
        try:
            server_id, size, rest = job.key[len(PREFIX):].split("|", 2)
            size_value = int(size)
            url = rest if rest.startswith(("http://", "https://")) else unprotect(job.secret)
        except (ValueError, RiftPanelError) as error:
            raise RiftPanelError("This download can't be continued. Please start it again from your server.") from error
        return self._servers.fetch(server_id, url, job.title, size_value, cancelled, progress, staging, folder)

    def upgrade(self, job):
        """A download saved by an older version, with its address in plain text: lock it."""
        if not job.key.startswith(PREFIX):
            return job
        try:
            server_id, size, rest = job.key[len(PREFIX):].split("|", 2)
        except ValueError:
            return job
        if not rest.startswith(("http://", "https://")):
            return job
        try:
            job.secret = locked_address(rest)
        except RiftPanelError:
            return job  # can't lock it here; it still works as it is
        job.key = f"{PREFIX}{server_id}|{size}|{hashlib.sha256(rest.encode()).hexdigest()[:24]}"
        return job
