"""Turns a page source into a proposed comic."""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable
from dataclasses import replace

from ...domain.exceptions import EmptyComicError, ImportCancelledError, RiftPanelError
from ...domain.arrangement import PageArrangement
from ...domain.models import Comic, ComicDetails, ImportProposal, Page, SkippedFile
from ...domain.metadata import suggest_details
from ...domain.ordering import find_order_notes, natural_key
from ..ports.page_source import ImageInspector, PageSource

log = logging.getLogger(__name__)

ProgressCallback = Callable[[int, int], None]


class ImportService:
    def __init__(self, inspector: ImageInspector) -> None:
        self._inspector = inspector

    def scan(
        self,
        source: PageSource,
        on_progress: ProgressCallback = lambda done, total: None,
        is_cancelled: Callable[[], bool] = lambda: False,
    ) -> ImportProposal:
        """Discover, validate and order pages. One bad file never stops the scan."""
        entries, skipped = source.list_entries()
        entries.sort(key=lambda entry: natural_key(entry.locator))
        pages: list[Page] = []
        on_progress(0, len(entries))
        for done, entry in enumerate(entries, start=1):
            if is_cancelled():
                raise ImportCancelledError("Import cancelled.")
            try:
                data = source.read(entry.locator)
                width, height = self._inspector.inspect(data)
                pages.append(
                    Page(
                        entry.locator,
                        width,
                        height,
                        len(data),
                        auto_order=len(pages),
                        checksum=hashlib.sha256(data).hexdigest(),
                    )
                )
            except RiftPanelError as error:
                log.warning("Skipped %s: %s", entry.locator, error)
                skipped.append(SkippedFile(entry.locator, str(error)))
            on_progress(done, len(entries))
        if is_cancelled():
            raise ImportCancelledError("Import cancelled.")
        if not pages:
            hint = f" {len(skipped)} file(s) could not be used." if skipped else ""
            raise EmptyComicError(f"No comic pages were found here.{hint}")
        comic = Comic(suggest_details(source.title), source.source_type, source.location, tuple(pages))
        notes = find_order_notes(page.locator for page in pages)
        return ImportProposal(comic, tuple(skipped), tuple(notes))

    @staticmethod
    def confirm(comic: Comic, arrangement: PageArrangement, details: ComicDetails) -> Comic:
        """Apply the user's edits to a proposed comic."""
        return replace(
            comic,
            details=replace(details, title=details.title.strip() or comic.title),
            pages=arrangement.pages(),
            excluded=arrangement.excluded(),
            cover_index=arrangement.cover,
            order_confirmed=True,
        )
