"""Tells the download queue where each download comes from: Discover, or one of the user's servers."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from ...domain.exceptions import RiftPanelError
from .discover_service import DiscoverService
from .server_service import ServerService

PREFIX = "srv|"


def server_key(server_id: str, url: str, size: int = 0) -> str:
    """A download from a server, written so it can be read back after a restart."""
    return f"{PREFIX}{server_id}|{size}|{url}"


class DownloadSources:
    """Where the download queue gets each download from."""

    def __init__(self, discover: DiscoverService, servers: ServerService) -> None:
        self._discover, self._servers = discover, servers

    def fetch_job(self, job, cancelled: Callable[[], bool], progress, staging: Path, folder: Path) -> Path:
        if not job.key.startswith(PREFIX):
            listing = self._discover.listing(job.key, cancelled)
            return self._discover.fetch(listing, job.language, cancelled, progress, staging, folder)
        try:
            server_id, size, url = job.key[len(PREFIX):].split("|", 2)
            size_value = int(size)
        except ValueError as error:
            raise RiftPanelError("This download can't be continued.") from error
        return self._servers.fetch(server_id, url, job.title, size_value, cancelled, progress, staging, folder)
