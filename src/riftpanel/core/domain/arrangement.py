"""The user's edits to a scanned page sequence. Original files are never touched."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from .models import Comic, Page

_UNDO_LIMIT = 200


@dataclass(frozen=True, slots=True)
class ArrangedPage:
    """``source`` is the page's position in the automatic order."""

    source: int
    rotation: int = 0


@dataclass(frozen=True, slots=True)
class _State:
    items: tuple[ArrangedPage, ...]
    cover: int  # source index, so it survives reordering


class PageArrangement:
    def __init__(self, pages: Sequence[Page]) -> None:
        if not pages:
            raise ValueError("an arrangement needs at least one page")
        self._pages = tuple(pages)
        self._initial = _State(tuple(ArrangedPage(i) for i in range(len(pages))), 0)
        self._state = self._initial
        self._undo: list[_State] = []

    @classmethod
    def of(cls, comic: Comic) -> PageArrangement:
        """Continue from a comic's saved order, rotations, left-out pages and cover."""
        everything = comic.all_pages
        arrangement = cls(everything)
        source = {page.locator: i for i, page in enumerate(everything)}
        arrangement._initial = arrangement._state = _State(
            tuple(ArrangedPage(source[p.locator], p.rotation) for p in comic.pages),
            source[comic.pages[comic.cover_index].locator],
        )
        return arrangement

    # -- reading ---------------------------------------------------------------
    @property
    def items(self) -> tuple[ArrangedPage, ...]:
        return self._state.items

    @property
    def cover(self) -> int:
        """Position of the cover in the current sequence."""
        return next(i for i, item in enumerate(self.items) if item.source == self._state.cover)

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def is_changed(self) -> bool:
        return self._state != self._initial

    @property
    def is_automatic_order(self) -> bool:
        return [item.source for item in self.items] == list(range(len(self._pages)))

    def page(self, position: int) -> Page:
        item = self.items[position]
        page = self._pages[item.source]
        return replace(page, rotation=item.rotation)

    def pages(self) -> tuple[Page, ...]:
        return tuple(self.page(i) for i in range(len(self.items)))

    def excluded(self) -> tuple[Page, ...]:
        included = {item.source for item in self.items}
        return tuple(page for i, page in enumerate(self._pages) if i not in included)

    # -- editing: each returns whether anything changed --------------------------
    def move(self, position: int, target: int) -> bool:
        """Move a page so that it ends up at ``target``."""
        if not self._valid(position):
            return False
        items = list(self.items)
        item = items.pop(position)
        items.insert(max(0, min(target, len(items))), item)
        return self._apply(items)

    def remove(self, position: int) -> bool:
        """Leave a page out. The last remaining page cannot be removed."""
        if not self._valid(position) or len(self.items) == 1:
            return False
        items = list(self.items)
        removed = items.pop(position)
        cover = items[0].source if removed.source == self._state.cover else self._state.cover
        return self._apply(items, cover)

    def remove_sources(self, sources: set[int]) -> bool:
        """Leave several pages out in one step. At least one page always stays."""
        items = [item for item in self.items if item.source not in sources]
        if not items:
            return False
        cover = self._state.cover if any(i.source == self._state.cover for i in items) else items[0].source
        return self._apply(items, cover)

    def rotate(self, position: int, degrees: int = 90) -> bool:
        if not self._valid(position) or degrees % 90:
            return False
        items = list(self.items)
        item = items[position]
        items[position] = replace(item, rotation=(item.rotation + degrees) % 360)
        return self._apply(items)

    def set_cover(self, position: int) -> bool:
        return self._valid(position) and self._apply(list(self.items), self.items[position].source)

    def reset_order(self) -> bool:
        """Back to the automatic order with every page included; keeps rotations and cover."""
        rotations = {item.source: item.rotation for item in self.items}
        return self._apply([ArrangedPage(i, rotations.get(i, 0)) for i in range(len(self._pages))])

    def undo(self) -> bool:
        if not self._undo:
            return False
        self._state = self._undo.pop()
        return True

    def _valid(self, position: int) -> bool:
        return 0 <= position < len(self.items)

    def _apply(self, items: Sequence[ArrangedPage], cover: int | None = None) -> bool:
        state = _State(tuple(items), self._state.cover if cover is None else cover)
        if state == self._state:
            return False
        self._undo.append(self._state)
        del self._undo[:-_UNDO_LIMIT]
        self._state = state
        return True
