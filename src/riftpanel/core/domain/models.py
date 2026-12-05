"""Plain data types. Nothing here knows about Qt, SQL or the file system."""

from __future__ import annotations

from dataclasses import dataclass

from .enums import PageLayout, ReadingDirection, SourceType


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
    rotation: int = 0  # clockwise degrees, applied on display only
    auto_order: int = 0  # place in the automatic order
    checksum: str = ""

    @property
    def filename(self) -> str:
        return self.locator.rsplit("/", 1)[-1]

    @property
    def aspect(self) -> float:
        ratio = self.width / self.height
        return 1 / ratio if self.rotation % 180 else ratio


@dataclass(frozen=True, slots=True)
class SkippedFile:
    locator: str
    reason: str


@dataclass(frozen=True, slots=True)
class ComicDetails:
    title: str
    series: str = ""
    issue_number: str = ""
    volume: str = ""
    description: str = ""


@dataclass(frozen=True, slots=True)
class Comic:
    details: ComicDetails
    source_type: SourceType
    source_location: str
    pages: tuple[Page, ...]
    excluded: tuple[Page, ...] = ()  # pages the user left out
    cover_index: int = 0
    order_confirmed: bool = False  # a manual order must never be re-sorted
    reading_direction: ReadingDirection | None = None  # None: use the app's default
    layout: PageLayout | None = None  # None: decided from the shape of the pages

    @property
    def title(self) -> str:
        return self.details.title

    @property
    def all_pages(self) -> tuple[Page, ...]:
        """Every page, including those left out, in automatic order."""
        return tuple(sorted(self.pages + self.excluded, key=lambda page: page.auto_order))


@dataclass(frozen=True, slots=True)
class ImportProposal:
    """What a scan found, before the user confirms it."""

    comic: Comic
    skipped: tuple[SkippedFile, ...] = ()
    order_notes: tuple[str, ...] = ()
