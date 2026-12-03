"""Builds the object graph. The only place where every layer meets."""

from __future__ import annotations

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

import shiboken6
from PySide6.QtCore import QObject, QUrl
from PySide6.QtQml import QQmlApplicationEngine

from .core.application.services.import_service import ImportService
from .core.application.services.library_service import LibraryService
from .core.domain.exceptions import LibraryError
from .core.infrastructure.cache.credits_store import CreditsStore
from .core.infrastructure.cache.thumbnail_cache import ThumbnailDiskCache
from .core.infrastructure.database.connection import Database
from .core.infrastructure.database.sqlite_repository import SqliteComicRepository
from .core.infrastructure.imaging.page_loader import PageLoader
from .core.infrastructure.imaging.processor import PillowImageProcessor
from .core.infrastructure.text.page_analysis import PageAnalyzer
from .core.infrastructure.settings.app_settings import AppSettings
from .desktop.bridge.image_provider import PageImageProvider
from .desktop.bridge.sound_engine import SoundEngine
from .desktop.viewmodels.bookmarks_viewmodel import BookmarksViewModel
from .desktop.viewmodels.check_viewmodel import CheckViewModel
from .desktop.viewmodels.credits_viewmodel import CreditsViewModel
from .desktop.viewmodels.extras_viewmodel import ExtrasViewModel
from .desktop.viewmodels.import_viewmodel import ImportViewModel
from .desktop.viewmodels.library_viewmodel import LibraryViewModel
from .desktop.viewmodels.maintenance_viewmodel import MaintenanceViewModel
from .desktop.viewmodels.reader_viewmodel import ReaderViewModel
from .desktop.viewmodels.settings_viewmodel import SettingsViewModel

log = logging.getLogger(__name__)

PACKAGE = Path(__file__).resolve().parent
RESOURCES = PACKAGE / "resources"


def data_directory() -> Path:
    override = os.environ.get("RIFTPANEL_DATA")
    if override:
        return Path(override)
    base = os.environ.get("LOCALAPPDATA")
    return (Path(base) if base else Path.home() / ".local/share") / "RiftPanel"


def configure_logging(directory: Path) -> None:
    # A packaged app has no console.
    handlers: list[logging.Handler] = [logging.StreamHandler()] if sys.stderr else []
    try:
        directory.mkdir(parents=True, exist_ok=True)
        handlers.append(
            RotatingFileHandler(
                directory / "riftpanel.log", maxBytes=1_000_000, backupCount=2, encoding="utf-8"
            )
        )
    except OSError:
        pass  # read-only profile: console logging still works
    logging.basicConfig(
        level=logging.INFO, handlers=handlers or [logging.NullHandler()], format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )


class Application(QObject):
    """Owns every long-lived object, in the order they must be shut down."""

    def __init__(self, data: Path, parent: QObject | None = None) -> None:
        super().__init__(parent)
        warning = ""
        try:
            self.database = Database(data / "library.db")
        except LibraryError as error:
            # Never touch a file we could not read; run without saving instead.
            log.exception("Library unavailable")
            warning = f"{error} Changes you make now will not be saved."
            self.database = Database(None)
        library = LibraryService(SqliteComicRepository(self.database))
        processor = PillowImageProcessor()
        self.thumbnails = ThumbnailDiskCache(data / "thumbnails")
        self.loader = PageLoader(processor, self.thumbnails)
        self.settings = SettingsViewModel(
            AppSettings(self.database, data / "settings.json"), self
        )
        analyzer = PageAnalyzer(data / "pages", processor)
        backs = CreditsStore(data / "backs.json")
        self.importer = ImportViewModel(ImportService(processor), library, self.loader, backs, self)
        self.extras = ExtrasViewModel(self.importer, analyzer, self)
        self.reader = ReaderViewModel(self.loader, self.settings, self)
        self.sounds = SoundEngine(RESOURCES / "sounds", self.settings, self)
        self.library = LibraryViewModel(library, self.loader, self.reader, warning, self)
        self.credits = CreditsViewModel(
            library, self.library, CreditsStore(data / "credits.json"), analyzer, self
        )
        self.check = CheckViewModel(library, self.library, analyzer, backs, self)
        self.bookmarks = BookmarksViewModel(library, self.reader, self)
        self.bookmarks.failed.connect(self.library.notify)
        self.maintenance = MaintenanceViewModel(
            library, self.loader, self.thumbnails, self.settings, self
        )
        self.importer.saved.connect(self._on_saved)
        self.importer.separated.connect(self._on_separated)
        self.importer.duplicateFound.connect(self.library.show_existing)

        self.engine = QQmlApplicationEngine()
        self.engine.addImageProvider("riftpanel", PageImageProvider(self.loader))
        context = self.engine.rootContext()
        for name, value in {
            "appSettings": self.settings,
            "importer": self.importer,
            "reader": self.reader,
            "library": self.library,
            "extras": self.extras,
            "check": self.check,
            "credits": self.credits,
            "bookmarks": self.bookmarks,
            "maintenance": self.maintenance,
            "sounds": self.sounds,
            "iconPath": QUrl.fromLocalFile(str(RESOURCES / "icons")).toString() + "/",
        }.items():
            context.setContextProperty(name, value)

    def _on_saved(self, comic_id: int, read: bool) -> None:
        self.library.refresh()
        self.library.select(comic_id)
        if read:
            self.library.read(comic_id)

    def _on_separated(self, first: int, read: bool) -> None:
        self.library.show_split(first)
        if read:
            self.library.read(first)

    def load(self) -> bool:
        self.engine.load(QUrl.fromLocalFile(str(PACKAGE / "desktop/qml/Main.qml")))
        return bool(self.engine.rootObjects())

    def shutdown(self) -> None:
        self.settings.flush()
        self.library.flush()
        # The window goes first: its bindings and image requests use everything below.
        shiboken6.delete(self.engine)
        self.importer.cancel()
        self.credits.shutdown()
        self.extras.shutdown()
        self.check.shutdown()
        self.loader.shutdown()
        self.thumbnails.cleanup()
        self.database.close()
