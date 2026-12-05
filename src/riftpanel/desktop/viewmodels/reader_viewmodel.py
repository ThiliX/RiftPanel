"""Reader state: which spread is open and which page sits on each side."""

from __future__ import annotations

from dataclasses import replace
from statistics import median

from PySide6.QtCore import Property, QObject, Signal, Slot

from ...core.domain.enums import PageLayout, PageMode, ReadingDirection
from ...core.domain.models import Comic
from ...core.domain.spread_calculator import SpreadCalculator
from ...core.domain.webtoon import is_webtoon, slices
from ...core.infrastructure.imaging.page_loader import PageLoader
from .settings_viewmodel import SettingsViewModel


class ReaderViewModel(QObject):
    comicChanged = Signal()
    layoutChanged = Signal()
    spreadChanged = Signal()
    positionChanged = Signal(int, int, bool)  # comic id, page, reached the end

    def __init__(self, loader: PageLoader, settings: SettingsViewModel, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._loader = loader
        self._settings = settings
        self._comic: Comic | None = None
        self._session = 0
        self._comic_id = 0
        self._layout_key: tuple = ()
        self._resume = 0  # the bookmarked page, when opened at the cover instead
        self._at_cover = False  # opened at the cover, which then stands alone
        self._calculator = SpreadCalculator(0)
        self._index = 0
        self._decode_height = 0
        self._decode_width = 0  # webtoons are decoded to the column's width
        self._revision = 0
        settings.changed.connect(self._on_settings)

    # -- opening and closing --------------------------------------------------
    def open(self, session: int, comic: Comic, page: int = 0, comic_id: int = 0, at_cover: bool = False, resume: int = 0) -> None:
        self.close()
        self._resume = resume
        self._at_cover = at_cover
        self._session, self._comic, self._comic_id = session, comic, comic_id
        self._rebuild()
        self._index = self._calculator.spread_for_page(page)
        self.comicChanged.emit()
        self.spreadChanged.emit()
        if len(self._calculator) == 1:
            self._report_position()

    def _report_position(self) -> None:
        at_end = self._index >= len(self._calculator) - 1
        # Looking around from the cover never moves the bookmark back.
        if self._resume and self.first_page < self._resume and not at_end:
            return
        self.positionChanged.emit(self._comic_id, self.first_page, at_end)

    @Slot()
    def close(self) -> None:
        if self._comic is None:
            return
        if self._session:
            self._loader.close(self._session)
        self._session, self._comic, self._comic_id, self._index = 0, None, 0, 0
        self._at_cover = False
        self._resume = 0
        self._rebuild()
        self.comicChanged.emit()

    def set_direction(self, direction: ReadingDirection | None) -> None:
        """Change the open comic's own reading direction."""
        if self._comic:
            self._comic = replace(self._comic, reading_direction=direction)
            self._on_settings()
            self.layoutChanged.emit()

    def set_layout(self, layout: PageLayout | None) -> None:
        """Read the open comic as a book or a webtoon (None: from the shape of its pages)."""
        if self._comic:
            self._comic = replace(self._comic, layout=layout)
            self._on_settings()
            self.layoutChanged.emit()

    def _on_settings(self) -> None:
        if self._settings.value("cover_alone"):
            self._at_cover = False  # from here on the setting decides
        if self._key() == self._layout_key:
            return
        page = self.first_page  # stay on the same page when the layout changes
        self._rebuild()
        self._index = self._calculator.spread_for_page(page)
        self.layoutChanged.emit()
        self.spreadChanged.emit()

    def _key(self) -> tuple:
        value = self._settings.value
        own = self._comic.reading_direction if self._comic else None
        direction = own.value if own else value("reading_direction")
        if self._comic and is_webtoon(self._comic.layout, self._comic.pages):
            return ("single", "ltr", False, "webtoon")  # one page after another, top to bottom
        return (value("page_mode"), direction, value("cover_alone") or self._at_cover, "book")

    def _rebuild(self) -> None:
        self._layout_key = self._key()
        mode, direction, cover_alone, _ = self._layout_key
        count = len(self._comic.pages) if self._comic else 0
        self._calculator = SpreadCalculator(
            count, PageMode(mode), ReadingDirection(direction), cover_alone
        )
        self._revision += 1
        self.layoutChanged.emit()

    # -- properties -----------------------------------------------------------
    @property
    def first_page(self) -> int:
        spread = self._calculator.spread(self._index)
        return spread.pages[0] if spread else 0

    @property
    def shown_pages(self) -> tuple[int, ...]:
        spread = self._calculator.spread(self._index)
        return tuple(spread.pages) if spread else ()

    def _direction(self) -> str:
        own = self._comic.reading_direction if self._comic else None
        return own.value if own else ""

    def _page_label(self) -> str:
        spread = self._calculator.spread(self._index)
        if not spread or not self._comic:
            return ""
        numbers = "–".join(str(page + 1) for page in spread.pages)
        return f"{numbers} / {len(self._comic.pages)}"

    def _layout(self) -> str:
        own = self._comic.layout if self._comic else None
        return own.value if own else ""

    def _page_aspect(self) -> float:
        # The median ignores the odd fold-out when choosing the book's shape.
        return median(p.aspect for p in self._comic.pages) if self._comic else 0.65

    resumePage = Property(int, lambda self: self._resume, notify=comicChanged)
    isOpen = Property(bool, lambda self: self._comic is not None, notify=comicChanged)
    title = Property(str, lambda self: self._comic.title if self._comic else "", notify=comicChanged)
    comicId = Property(int, lambda self: self._comic_id, notify=comicChanged)
    session = Property(int, lambda self: self._session, notify=comicChanged)
    pageCount = Property(int, lambda self: len(self._comic.pages) if self._comic else 0, notify=comicChanged)
    pageAspect = Property(float, _page_aspect, notify=comicChanged)
    revision = Property(int, lambda self: self._revision, notify=layoutChanged)
    spreadCount = Property(int, lambda self: len(self._calculator), notify=layoutChanged)
    rightToLeft = Property(
        bool, lambda self: self._layout_key[1:2] == ("rtl",), notify=layoutChanged
    )
    ownDirection = Property(str, _direction, notify=layoutChanged)  # "" follows the default
    ownLayout = Property(str, _layout, notify=layoutChanged)  # "" decides from the pages
    webtoon = Property(bool, lambda self: self._layout_key[3:] == ("webtoon",), notify=layoutChanged)
    singlePage = Property(
        bool, lambda self: self._layout_key[:1] == ("single",), notify=layoutChanged
    )
    spreadIndex = Property(int, lambda self: self._index, notify=spreadChanged)
    pageLabel = Property(str, _page_label, notify=spreadChanged)

    # -- used by QML --------------------------------------------------------------
    @Slot(int, str, result=int)
    def pageAt(self, spread_index: int, side: str) -> int:  # noqa: N802
        """Page index on the "left" or "right" of a spread, or -1."""
        spread = self._calculator.spread(spread_index)
        if spread is None:
            return -1
        page = spread.left if side == "left" else spread.right
        return -1 if page is None else page

    @Slot(int)
    def goToSpread(self, index: int) -> None:  # noqa: N802
        index = max(0, min(index, len(self._calculator) - 1))
        if len(self._calculator) and index != self._index:
            self._index = index
            self.spreadChanged.emit()
            self._report_position()
            self._preload()

    @Slot(int, result=int)
    def spreadOf(self, page: int) -> int:  # noqa: N802
        return self._calculator.spread_for_page(page)

    @Slot(int)
    def goToPage(self, page: int) -> None:  # noqa: N802
        self.goToSpread(self._calculator.spread_for_page(page))

    @Slot(int, result=float)
    def aspectOf(self, page: int) -> float:  # noqa: N802
        """Width / height of a page as shown."""
        if self._comic and 0 <= page < len(self._comic.pages):
            return self._comic.pages[page].aspect
        return 0.65

    @Slot(int, int, result="QVariantList")
    def slicesOf(self, page: int, width: int) -> list[float]:  # noqa: N802
        """For a webtoon: the pieces a page is shown in, as shares of its height."""
        if self._comic and 0 <= page < len(self._comic.pages):
            return slices(self._comic.pages[page], width)
        return [1.0]

    @Slot(int)
    def setDecodeWidth(self, width: int) -> None:  # noqa: N802
        """A webtoon reports the pixel width of its column."""
        if width != self._decode_width:
            self._decode_width = width
            self._preload()

    @Slot(int)
    def setDecodeHeight(self, height: int) -> None:  # noqa: N802
        """QML reports the pixel height it displays pages at."""
        if height != self._decode_height:
            self._decode_height = height
            self._preload()

    def _preload(self) -> None:
        if not self._session:
            return
        if self._layout_key[3:] == ("webtoon",):
            if self._decode_width:  # the pages below come next; one above, for scrolling back
                ahead = [p for p in range(self._index, self._index + 4) if p < len(self._calculator)]
                self._loader.preload(self._session, ahead + [self._index - 1] * (self._index > 0), self._decode_width, 0)
            return
        if not self._decode_height:
            return
        pages: list[int] = []
        for offset in (0, 1, -1, 2):
            spread = self._calculator.spread(self._index + offset)
            if spread:
                pages.extend(spread.pages)
        self._loader.preload(self._session, pages, 0, self._decode_height)
