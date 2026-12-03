"""Page list and comic details being edited before a comic is opened."""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QByteArray,
    QModelIndex,
    QObject,
    Qt,
    Signal,
    Slot,
)

from ...core.domain.arrangement import PageArrangement
from ...core.domain.models import Comic, ComicDetails

_ROLES = {
    Qt.ItemDataRole.UserRole + 1: b"source",
    Qt.ItemDataRole.UserRole + 2: b"name",
    Qt.ItemDataRole.UserRole + 3: b"turn",
    Qt.ItemDataRole.UserRole + 4: b"isCover",
}


class PageListModel(QAbstractListModel):
    """Read-only view of an arrangement; the view model announces changes."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.arrangement: PageArrangement | None = None

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802, B008
        if parent.isValid() or self.arrangement is None:
            return 0
        return len(self.arrangement.items)

    def roleNames(self) -> dict[int, QByteArray]:  # noqa: N802
        return {int(role): QByteArray(name) for role, name in _ROLES.items()}

    def data(self, index: QModelIndex, role: int = 0):
        if self.arrangement is None or not 0 <= index.row() < self.rowCount():
            return None
        row = index.row()
        match _ROLES.get(role):
            case b"source":
                return self.arrangement.items[row].source
            case b"name":
                return self.arrangement.page(row).filename
            case b"turn":
                return self.arrangement.items[row].rotation
            case b"isCover":
                return self.arrangement.cover == row
        return None

    def refresh(self) -> None:
        if self.rowCount():
            self.dataChanged.emit(self.index(0), self.index(self.rowCount() - 1))


def _detail(key: str, notify: Signal) -> Property:
    def write(self, value: str) -> None:
        if getattr(self.details, key) != value:
            self.details = replace(self.details, **{key: value})
            self.detailsChanged.emit()

    return Property(str, lambda self: getattr(self.details, key), write, notify=notify)


class OrganizerViewModel(QObject):
    pagesChanged = Signal()
    selectedChanged = Signal()
    detailsChanged = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._model = PageListModel(self)
        self._selected = 0
        self.back = self._original_back = ""  # locator the user chose as the back cover
        self.details = ComicDetails("")
        self._original_details = self.details

    @property
    def arrangement(self) -> PageArrangement:
        assert self._model.arrangement is not None
        return self._model.arrangement

    def load(self, comic: Comic, back: str = "") -> None:
        self.back = self._original_back = back
        self._model.beginResetModel()
        self._model.arrangement = PageArrangement.of(comic)
        self._model.endResetModel()
        self.details = self._original_details = comic.details
        self._selected = 0
        self.detailsChanged.emit()
        self._announce()

    def _announce(self) -> None:
        self.pagesChanged.emit()
        self.selectedChanged.emit()

    def _item(self):
        items = self._model.arrangement.items if self._model.arrangement else ()
        return items[self._selected] if 0 <= self._selected < len(items) else None

    def _query(self, name: str, default):
        return getattr(self._model.arrangement, name) if self._model.arrangement else default

    # -- properties -----------------------------------------------------------
    model = Property(QObject, lambda self: self._model, constant=True)
    count = Property(int, lambda self: self._model.rowCount(), notify=pagesChanged)
    canUndo = Property(bool, lambda self: self._query("can_undo", False), notify=pagesChanged)
    automaticOrder = Property(
        bool, lambda self: self._query("is_automatic_order", True), notify=pagesChanged
    )
    coverIndex = Property(int, lambda self: self._query("cover", 0), notify=pagesChanged)
    selectedSource = Property(
        int, lambda self: i.source if (i := self._item()) else -1, notify=selectedChanged
    )
    selectedTurn = Property(
        int, lambda self: i.rotation if (i := self._item()) else 0, notify=selectedChanged
    )
    selectedName = Property(
        str,
        lambda self: self.arrangement.page(self._selected).filename if self._item() else "",
        notify=selectedChanged,
    )

    def _set_selected(self, index: int) -> None:
        index = max(0, min(index, self._model.rowCount() - 1))
        if index != self._selected:
            self._selected = index
            self.selectedChanged.emit()

    selected = Property(int, lambda self: self._selected, _set_selected, notify=selectedChanged)

    title = _detail("title", detailsChanged)
    series = _detail("series", detailsChanged)
    issueNumber = _detail("issue_number", detailsChanged)
    volume = _detail("volume", detailsChanged)
    description = _detail("description", detailsChanged)

    @Slot(result=bool)
    def hasEdits(self) -> bool:  # noqa: N802
        return (self.details, self.back) != (self._original_details, self._original_back) or self._query("is_changed", False)

    # -- actions --------------------------------------------------------------
    @Slot(int, int)
    def move(self, position: int, target: int) -> None:
        count = self._model.rowCount()
        target = max(0, min(target, count - 1))
        if not 0 <= position < count or position == target:
            return
        root = QModelIndex()
        # Qt counts the destination before the row is taken out.
        self._model.beginMoveRows(
            root, position, position, root, target + 1 if target > position else target
        )
        self.arrangement.move(position, target)
        self._model.endMoveRows()
        self._model.refresh()
        self._selected = target
        self._announce()

    @Slot(int)
    def remove(self, position: int) -> None:
        if not 0 <= position < self._model.rowCount() or self._model.rowCount() == 1:
            return
        self._model.beginRemoveRows(QModelIndex(), position, position)
        self.arrangement.remove(position)
        self._model.endRemoveRows()
        self._model.refresh()
        self._selected = max(0, min(self._selected, self._model.rowCount() - 1))
        self._announce()

    @property
    def model_arrangement(self) -> PageArrangement | None:
        return self._model.arrangement

    def remove_sources(self, sources: set[int]) -> None:
        self._replace_all(lambda: self.arrangement.remove_sources(sources))

    @Slot(int)
    def rotate(self, position: int) -> None:
        if self.arrangement.rotate(position):
            self._model.refresh()
            self._announce()

    @Slot(int)
    def setCover(self, position: int) -> None:  # noqa: N802
        if self.arrangement.set_cover(position):
            self._model.refresh()
            self._announce()

    @Slot(int)
    def setBack(self, position: int) -> None:  # noqa: N802
        """Choose a back cover, or choose it again to leave the choice to RiftPanel."""
        if 0 <= position < self._model.rowCount():
            locator = self.arrangement.page(position).locator
            self.back = "" if self.back == locator else locator
            self._announce()

    backIsSelected = Property(
        bool,
        lambda self: bool(self.back) and self._item() is not None
        and self.arrangement.page(self._selected).locator == self.back,
        notify=selectedChanged,
    )

    @Slot()
    def resetOrder(self) -> None:  # noqa: N802
        self._replace_all(self.arrangement.reset_order)

    @Slot()
    def undo(self) -> None:
        self._replace_all(self.arrangement.undo)

    def _replace_all(self, change) -> None:
        self._model.beginResetModel()
        change()
        self._model.endResetModel()
        self._selected = max(0, min(self._selected, self._model.rowCount() - 1))
        self._announce()
