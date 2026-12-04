"""The mouse's back button does what Esc does: close what is open, or go back a screen."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QGuiApplication, QKeyEvent


class BackButton(QObject):
    """Watches a window and turns a press of the mouse's back button into Esc.
    Every screen already knows what Esc means for it, so nothing else needs to change."""

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802
        kind = event.type()
        if kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick, QEvent.Type.MouseButtonRelease) \
                and event.button() == Qt.MouseButton.BackButton:
            if kind != QEvent.Type.MouseButtonRelease:
                window = watched
                for press in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
                    QGuiApplication.sendEvent(window, QKeyEvent(press, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier))
            return True  # never seen as a click anywhere
        return False
