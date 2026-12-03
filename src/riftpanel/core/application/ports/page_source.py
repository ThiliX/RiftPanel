"""What the application needs from any place pages can be stored."""

from __future__ import annotations

from typing import Protocol

from ...domain.enums import SourceType
from ...domain.models import SkippedFile, SourceEntry


class PageSource(Protocol):
    source_type: SourceType
    location: str
    title: str

    def list_entries(self) -> tuple[list[SourceEntry], list[SkippedFile]]:
        """Return candidate pages (unsorted) and the files that were refused."""

    def read(self, locator: str) -> bytes:
        """Return one page's bytes. Must be safe to call from several threads."""

    def read_info(self) -> bytes | None:
        """The comic's ComicInfo.xml, if it has one of a sensible size."""

    def close(self) -> None: ...


class ImageInspector(Protocol):
    def inspect(self, data: bytes) -> tuple[int, int]:
        """Validate an image and return its displayed (width, height)."""
