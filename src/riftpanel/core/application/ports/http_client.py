"""What the application needs from the internet."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Protocol

from ...domain.network import Service

Progress = Callable[[int, int], None]  # bytes so far, total (0 = unknown)


@dataclass(frozen=True, slots=True)
class Answer:
    status: int
    headers: Mapping[str, str]  # lower-case names
    body: bytes = b""


class HttpTransport(Protocol):
    """One request, with no retries. Blocks, so call it off the UI thread."""

    def get(
        self,
        service: Service,
        url: str,
        headers: Mapping[str, str],
        limit: int,
        stopped: Callable[[], bool],
        write: Callable[[bytes], None] | None = None,
        progress: Progress = lambda done, total: None,
    ) -> Answer:
        """``write`` receives the body in pieces; without it the body is returned."""

    def send(
        self,
        service: Service,
        url: str,
        method: str,
        payload: bytes,
        headers: Mapping[str, str],
        limit: int,
        stopped: Callable[[], bool],
    ) -> Answer:
        """POST or PATCH a small JSON body. Never follows a redirect."""
