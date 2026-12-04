"""A frozen window leaves a note saying where each thread was."""

import io
import time

from PySide6.QtGui import QGuiApplication

from riftpanel.desktop.freeze_watch import FreezeWatch


def test_a_freeze_is_written_down_and_so_is_the_recovery(tmp_path):
    app = QGuiApplication.instance() or QGuiApplication([])
    out = (tmp_path / "crash.txt").open("w+", encoding="utf-8")
    watch = FreezeWatch(out, limit=1.5)
    try:
        time.sleep(3.5)  # the UI thread is blocked: no ticks
        end = time.monotonic() + 2.5
        while time.monotonic() < end:
            app.processEvents()
            time.sleep(0.05)
    finally:
        watch.stop()
    out.seek(0)
    text = out.read()
    out.close()
    assert "stopped responding" in text and "test_freeze_watch.py" in text  # where the UI thread was stuck
    assert "answered again" in text
