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

from . import __version__
from .core.application.services.download_queue import DownloadQueue
from .core.application.services.download_sources import DownloadSources
from .core.application.services.server_service import ServerService
from .core.application.services.discover_service import DiscoverService
from .core.application.services.import_service import ImportService
from .core.application.services.internet_service import InternetService
from .core.application.services.metron_service import MetronService
from .core.application.services.library_service import LibraryService
from .core.application.services.sync_service import SyncService
from .core.application.services.watch_service import WatchService
from .core.domain.exceptions import LibraryError
from .core.infrastructure.cache.credits_store import CreditsStore
from .core.infrastructure.cache.thumbnail_cache import ThumbnailDiskCache
from .core.infrastructure.database.connection import Database
from .core.infrastructure.database.sqlite_repository import SqliteComicRepository
from .core.infrastructure.imaging.page_loader import PageLoader
from .core.infrastructure.imaging.processor import PillowImageProcessor
from .core.infrastructure.secrets.secret_store import SecretStore
from .core.infrastructure.text.page_analysis import PageAnalyzer
from .core.infrastructure.settings.app_settings import AppSettings
from .desktop.bridge.image_provider import PageImageProvider
from .desktop.bridge.sound_engine import SoundEngine
from .desktop.network.local_only import DeadEnd, LocalOnly
from .desktop.network.qt_transport import QtTransport
from .desktop.viewmodels.bookmarks_viewmodel import BookmarksViewModel
from .desktop.viewmodels.check_viewmodel import CheckViewModel
from .desktop.viewmodels.credits_viewmodel import CreditsViewModel
from .desktop.viewmodels.discover_viewmodel import DiscoverViewModel
from .desktop.viewmodels.downloads_viewmodel import DownloadsViewModel
from .desktop.viewmodels.servers_viewmodel import ServersViewModel
from .desktop.viewmodels.extras_viewmodel import ExtrasViewModel
from .desktop.viewmodels.import_viewmodel import ImportViewModel
from .desktop.viewmodels.internet_viewmodel import InternetViewModel
from .desktop.viewmodels.metron_viewmodel import TOKEN, MetronViewModel
from .desktop.viewmodels.library_viewmodel import LibraryViewModel
from .desktop.viewmodels.maintenance_viewmodel import MaintenanceViewModel
from .desktop.viewmodels.preview_viewmodel import PreviewViewModel
from .desktop.viewmodels.reader_viewmodel import ReaderViewModel
from .desktop.viewmodels.settings_viewmodel import SettingsViewModel
from .desktop.viewmodels.sync_viewmodel import SyncViewModel
from .desktop.viewmodels.watch_viewmodel import WatchViewModel

log = logging.getLogger(__name__)

PACKAGE = Path(__file__).resolve().parent
RESOURCES = PACKAGE / "resources"


def data_directory() -> Path:
    override = os.environ.get("RIFTPANEL_DATA")
    if override:
        return Path(override)
    base = os.environ.get("LOCALAPPDATA")
    return (Path(base) if base else Path.home() / ".local/share") / "RiftPanel"


def comics_folder() -> Path:
    """Where downloaded comics are kept: the user's Documents, where they can find them."""
    override = os.environ.get("RIFTPANEL_COMICS")
    if override:
        return Path(override)
    from PySide6.QtCore import QStandardPaths

    documents = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    return Path(documents or Path.home()) / "RiftPanel" / "Comics"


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
        self._transport = QtTransport(__version__)
        self.internet = InternetService(self._transport, lambda: self.settings.value("internet_enabled"))
        self.secrets = SecretStore(data / "keys.json")
        self.connection = InternetViewModel(self.internet, self.settings, self)
        discover = DiscoverService(self.internet, data / "discover", comics_folder())
        self._metron_service = MetronService(self.internet, lambda: self.secrets.get(TOKEN), data / "metron")
        self.discover = DiscoverViewModel(
            discover, self.settings, processor, self.thumbnails, self._metron_service,
            lambda: self.secrets.has(TOKEN), self,
        )
        analyzer = PageAnalyzer(data / "pages", processor)
        backs = CreditsStore(data / "backs.json")
        self.importer = ImportViewModel(ImportService(processor), library, self.loader, backs, self)
        self.extras = ExtrasViewModel(self.importer, analyzer, self)
        self.reader = ReaderViewModel(self.loader, self.settings, self)
        self.preview = PreviewViewModel(self.loader, self.settings, self)
        self.sounds = SoundEngine(RESOURCES / "sounds", self.settings, self)
        self.library = LibraryViewModel(library, self.loader, self.reader, warning, self)
        credits_store = CreditsStore(data / "credits.json")
        self.credits = CreditsViewModel(library, self.library, credits_store, analyzer, self)
        self.metron = MetronViewModel(
            self._metron_service, self.secrets,
            self.settings, library, self.library, credits_store, CreditsStore(data / "metron.json"), self,
        )
        self.check = CheckViewModel(library, self.library, analyzer, backs, self)
        self.bookmarks = BookmarksViewModel(library, self.reader, self)
        self.bookmarks.failed.connect(self.library.notify)
        self.maintenance = MaintenanceViewModel(
            library, self.loader, self.thumbnails, self.settings, self
        )
        server_service = ServerService(self.internet, self.secrets, data / "servers.json")
        self.downloads = DownloadsViewModel(
            lambda folder, ready, changed: DownloadQueue(
                DownloadSources(discover, server_service), data / "downloads.json", data / "downloading", folder,
                lambda: self.settings.value("internet_enabled"), ready, changed,
            ),
            ImportService(processor), library, self.library, self.settings, comics_folder(), self,
        )
        self.servers = ServersViewModel(server_service, self.downloads, processor, self.thumbnails, library, self)
        self.sync = SyncViewModel(
            SyncService(server_service, self.internet), server_service, library, self.library, self.downloads,
            self.settings, self,
        )
        self.watch = WatchViewModel(
            WatchService(data / "watch.json"),
            ImportService(processor), library, self.library, self,
        )
        self.importer.saved.connect(self._on_saved)
        self.importer.separated.connect(self._on_separated)
        self.importer.duplicateFound.connect(self.library.show_existing)

        self.engine = QQmlApplicationEngine()
        self._local_only = LocalOnly()
        self.engine.addUrlInterceptor(self._local_only)
        self._dead_end = DeadEnd()
        self.engine.setNetworkAccessManagerFactory(self._dead_end)
        self.engine.addImageProvider("riftpanel", PageImageProvider(self.loader, self.discover, self.servers))
        context = self.engine.rootContext()
        for name, value in {
            "appSettings": self.settings,
            "importer": self.importer,
            "reader": self.reader,
            "preview": self.preview,
            "connection": self.connection,
            "discover": self.discover,
            "downloads": self.downloads,
            "servers": self.servers,
            "watch": self.watch,
            "sync": self.sync,
            "metron": self.metron,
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
        roots = self.engine.rootObjects()
        if roots:
            from .desktop.back_button import BackButton

            self._back_button = BackButton(self)
            roots[0].installEventFilter(self._back_button)
        return bool(roots)

    def shutdown(self) -> None:
        self.library.flush()
        self.sync.shutdown()  # the last reading place goes to the user's server first
        self.internet.shutdown()
        self.discover.shutdown()
        self.downloads.shutdown()
        self.watch.shutdown()
        self.servers.shutdown()
        self.metron.shutdown()
        self.settings.flush()
        self.library.flush()
        # The window goes first: its bindings and image requests use everything below.
        shiboken6.delete(self.engine)
        self.importer.cancel()
        self.credits.shutdown()
        self.extras.shutdown()
        self.check.shutdown()
        self._transport.close()
        self.loader.shutdown()
        self.thumbnails.cleanup()
        self.database.close()
