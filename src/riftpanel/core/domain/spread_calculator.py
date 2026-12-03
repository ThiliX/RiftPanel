"""Maps a page sequence onto the physical spreads of an open book."""

from __future__ import annotations

from dataclasses import dataclass

from .enums import PageMode, ReadingDirection


@dataclass(frozen=True, slots=True)
class Spread:
    """Page indexes on the physical left and right; ``None`` means no page there."""

    left: int | None
    right: int | None

    @property
    def pages(self) -> tuple[int, ...]:
        """Pages in ascending (reading) order."""
        return tuple(sorted(p for p in (self.left, self.right) if p is not None))


class SpreadCalculator:
    def __init__(
        self,
        page_count: int,
        mode: PageMode = PageMode.DOUBLE,
        direction: ReadingDirection = ReadingDirection.LEFT_TO_RIGHT,
        cover_alone: bool = True,
    ) -> None:
        if page_count < 0:
            raise ValueError("page_count cannot be negative")
        rtl = direction is ReadingDirection.RIGHT_TO_LEFT
        self._spreads: list[Spread] = []
        self._page_to_spread: dict[int, int] = {}

        # Each pair is (verso, recto): the earlier and later side of one opening.
        pairs: list[tuple[int | None, int | None]] = []
        if mode is PageMode.SINGLE or page_count == 1:
            pairs = [(None, page) for page in range(page_count)]
        else:
            first = 0
            if cover_alone and page_count:
                pairs.append((None, 0))
                first = 1
            for page in range(first, page_count, 2):
                pairs.append((page, page + 1 if page + 1 < page_count else None))

        for verso, recto in pairs:
            spread = Spread(recto, verso) if rtl else Spread(verso, recto)
            for page in spread.pages:
                self._page_to_spread[page] = len(self._spreads)
            self._spreads.append(spread)

    def __len__(self) -> int:
        return len(self._spreads)

    @property
    def spreads(self) -> tuple[Spread, ...]:
        return tuple(self._spreads)

    def spread(self, index: int) -> Spread | None:
        return self._spreads[index] if 0 <= index < len(self._spreads) else None

    def spread_for_page(self, page: int) -> int:
        """Spread containing ``page``; out-of-range pages go to the nearest end."""
        if not self._spreads:
            return 0
        return self._page_to_spread[max(0, min(page, len(self._page_to_spread) - 1))]
