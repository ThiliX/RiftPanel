"""Plain data types. Nothing here knows about Qt, SQL or the file system."""

from __future__ import annotations

from dataclasses import dataclass

from .enums import SourceType


@dataclass(frozen=True, slots=True)
class SourceEntry:
    """A candidate page file. ``locator`` is a '/'-separated path inside its source."""

    locator: str
    size: int

    @property
    def filename(self) -> str:
        return self.locator.rsplit("/", 1)[-1]


@dataclass(frozen=True, slots=True)
class Page:
    locator: str
    width: int
    height: int
    file_size: int

    @property
    def filename(self) -> str:
        return self.locator.rsplit("/", 1)[-1]

    @property
    def aspect(self) -> float:
        return self.width / self.height


@dataclass(frozen=True, slots=True)
class SkippedFile:
    locator: str
    reason: str


@dataclass(frozen=True, slots=True)
class Comic:
    title: str
    source_type: SourceType
    source_location: str
    pages: tuple[Page, ...]


@dataclass(frozen=True, slots=True)
class ImportProposal:
    """What a scan found, before the user confirms it."""

    comic: Comic
    skipped: tuple[SkippedFile, ...] = ()
    order_notes: tuple[str, ...] = ()
