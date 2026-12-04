"""Writes down where every thread was if the window stops responding, so a freeze can be found."""

from __future__ import annotations

import faulthandler
import threading
import time
from typing import TextIO

from PySide6.QtCore import QObject, QTimer


class FreezeWatch(QObject):
    """The UI thread ticks every second; a watcher thread notices when the ticks stop."""

    def __init__(self, out: TextIO, limit: float = 10.0, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._out, self._limit = out, limit
        self._beat = time.monotonic()
        self._stop = threading.Event()
        self._timer = QTimer(self, interval=1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self._thread = threading.Thread(target=self._watch, name="freeze-watch", daemon=True)
        self._thread.start()

    def _tick(self) -> None:
        self._beat = time.monotonic()

    def _watch(self) -> None:
        reported, last_look = 0.0, time.monotonic()
        while not self._stop.wait(1.0):
            now = time.monotonic()
            if now - last_look > self._limit:  # the computer was asleep, not the app
                self._beat = now
            last_look = now
            stuck = now - self._beat
            try:
                if stuck > self._limit and not reported:
                    reported = self._beat
                    self._out.write(f"\nRiftPanel stopped responding at {time.strftime('%H:%M:%S')}. Where each thread was:\n")
                    self._out.flush()
                    faulthandler.dump_traceback(self._out, all_threads=True)
                    self._out.flush()
                elif reported and self._beat != reported:
                    self._out.write(f"It answered again after {self._beat - reported:.0f} s.\n")
                    self._out.flush()
                    reported = 0.0
            except (OSError, ValueError):
                return  # the file is closed

    def stop(self) -> None:
        self._stop.set()
        self._timer.stop()
