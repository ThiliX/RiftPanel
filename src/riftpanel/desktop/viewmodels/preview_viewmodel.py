"""The book on the settings screen. It follows the settings like the real reader."""

from __future__ import annotations

from PySide6.QtCore import Slot

from ...core.infrastructure.sources.demo_source import DemoPageSource, demo_comic
from .reader_viewmodel import ReaderViewModel


class PreviewViewModel(ReaderViewModel):
    @Slot(int)
    def show(self, page: int) -> None:
        if self._comic is None:
            comic = demo_comic()
            self.open(self._loader.open(comic, DemoPageSource()), comic, page)
        else:
            self.goToPage(page)
