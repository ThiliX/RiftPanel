"""Entry point: ``python -m riftpanel [comic folder or archive]``."""

from __future__ import annotations

import argparse
import ctypes
import logging
import sys

from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQuickControls2 import QQuickStyle

from . import __version__
from .bootstrap import RESOURCES, Application, configure_logging, data_directory


def _report_failure(text: str) -> None:
    """Show a message even when the interface itself cannot start."""
    if sys.platform == "win32" and sys.stderr is None:
        ctypes.windll.user32.MessageBoxW(None, text, "RiftPanel", 0x10)


def _log_unexpected(kind, error, trace) -> None:
    logging.getLogger(__name__).error("Unexpected error", exc_info=(kind, error, trace))


def _trace_crashes(data) -> None:
    """If the app ever crashes inside Qt, write where each thread was to crash.txt."""
    try:
        import faulthandler

        global _CRASH_FILE
        _CRASH_FILE = (data / "crash.txt").open("w", encoding="utf-8")
        faulthandler.enable(_CRASH_FILE, all_threads=True)
    except (OSError, RuntimeError):
        pass


_CRASH_FILE = None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="riftpanel", description="RiftPanel - Stories Beyond Reality.")
    parser.add_argument("comic", nargs="?", help="image folder, CBZ, ZIP, CBR or RAR to open")
    parser.add_argument("--version", action="version", version=__version__)
    arguments = parser.parse_args(argv)

    data = data_directory()
    configure_logging(data)
    _trace_crashes(data)
    sys.excepthook = _log_unexpected
    app = QGuiApplication(sys.argv[:1])
    app.setApplicationName("RiftPanel")
    app.setApplicationVersion(__version__)
    app.setWindowIcon(QIcon(str(RESOURCES / "icons/riftpanel.svg")))
    QQuickStyle.setStyle("Basic")

    watch = None
    if _CRASH_FILE is not None:
        from .desktop.freeze_watch import FreezeWatch

        watch = FreezeWatch(_CRASH_FILE, parent=app)
    application = Application(data)
    if not application.load():
        logging.getLogger(__name__).critical("The interface could not be loaded.")
        application.shutdown()
        _report_failure(f"RiftPanel could not start. Details are in {data / 'riftpanel.log'}")
        return 1
    if arguments.comic:
        application.importer.open_path(arguments.comic)
    try:
        return app.exec()
    finally:
        if watch is not None:
            watch.stop()
        application.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
