"""The Discover screen: free comics to find, read about and download."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from concurrent.futures import CancelledError, Future, ThreadPoolExecutor

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from ...core.application.services.discover_service import DiscoverService
from ...core.application.services.metron_service import MetronService
from ...core.domain.credits import to_text
from ...core.domain.discover import CLASSIC, PEPPER, Listing, search
from ...core.domain.elsewhere import places
from ...core.domain.exceptions import RiftPanelError
from ...core.domain.metron import ATTRIBUTION
from ...core.domain.network import InternetOffError, RequestCancelledError
from ...core.infrastructure.imaging.processor import DecodedImage, PillowImageProcessor
from ...core.infrastructure.cache.thumbnail_cache import ThumbnailDiskCache
from .settings_viewmodel import SettingsViewModel

log = logging.getLogger(__name__)
METRON_SOURCE = "metron"
_COVER = (360, 540)


class DiscoverViewModel(QObject):
    changed = Signal()
    picked = Signal()
    _loaded = Signal(int, object, str)
    _detailed = Signal(str, object, str)
    _searched = Signal(int, str, object, str)  # search number, words, listings, problem

    def __init__(self, service: DiscoverService, settings: SettingsViewModel, processor: PillowImageProcessor,
                 thumbnails: ThumbnailDiskCache, metron: MetronService | None = None,
                 has_token: Callable[[], bool] = lambda: False, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._service, self._settings, self._processor, self._thumbnails = service, settings, processor, thumbnails
        self._metron, self._has_token = metron, has_token
        self._big_note = ""  # why Marvel and DC are missing, if they are
        self._all: list[Listing] = []
        self._state = "idle"  # idle, loading, ready, failed
        self._error = ""
        self._query, self._source = "", ""
        self._load_id = 0
        self._chosen: Listing | None = None
        self._facts: dict = {}
        self._languages: dict[str, str] = {}
        self._stop = threading.Event()
        # Covers are fetched several at a time; the picture provider asks one at a time.
        # Each source has its own workers, so one slow source never holds up the others.
        self._pools: dict[str, ThreadPoolExecutor] = {}
        self._covers: dict[str, Future] = {}
        self._covers_lock = threading.Lock()
        # The wider Internet Archive search, run a moment after typing stops.
        self._wide: list[Listing] = []
        self._wide_words = ""
        self._wide_state = ""  # "", searching, done, failed
        self._wide_note = ""
        self._search_id = 0
        self._typing = QTimer(self, singleShot=True, interval=700)
        self._typing.timeout.connect(self._search_wide)
        self._searched.connect(self._on_searched)
        self._loaded.connect(self._on_loaded)
        self._detailed.connect(self._on_detailed)
        settings.changed.connect(self._on_settings)

    def _run(self, work, name: str) -> None:
        threading.Thread(target=work, name=name, daemon=True).start()

    @staticmethod
    def _message(error: Exception) -> str:
        return str(error) if isinstance(error, RiftPanelError) else "Something went wrong. Please try again."

    @Slot()
    def _on_settings(self) -> None:
        if not self._settings.value("internet_enabled") and self._state in ("loading", "failed"):
            self._load_id += 1
            self._state = "idle"
            self.changed.emit()

    # -- the list --------------------------------------------------------------
    @Slot()
    def load(self) -> None:
        if not self._settings.value("internet_enabled") or self._state in ("loading", "ready"):
            return
        self._load_id += 1
        number = self._load_id
        self._state, self._error = "loading", ""
        self.changed.emit()

        def work() -> None:
            found, error = None, ""
            try:
                found = self._service.listings(self._stop.is_set)
                if PEPPER in {f.source for f in found}:
                    self._languages = self._service.language_names(self._stop.is_set)
                found += self._big_publishers()
            except (InternetOffError, RequestCancelledError):
                return
            except Exception as problem:
                if not isinstance(problem, RiftPanelError):
                    log.exception("Discover list failed")
                error = self._message(problem)
            self._emit(self._loaded, number, found, error)

        self._run(work, "discover")

    def _big_publishers(self) -> list[Listing]:
        """New Marvel and DC issues, through the user's own Metron token. Never required."""
        self._big_note = ""
        if self._metron is None or not self._has_token():
            self._big_note = "token"
            return []
        found: list[Listing] = []
        try:
            for publisher, label in (("Marvel", "Marvel"), ("DC Comics", "DC")):
                for r in self._metron.new_releases(publisher, self._stop.is_set):  # noqa: B007
                    found.append(Listing(
                        f"mt-{r.id}", METRON_SOURCE, r.title, label, int(r.store_date[:4] or 0) if r.store_date[:4].isdigit() else 0,
                        "", "", r.image, False, (), {"id": str(r.id), "date": r.store_date, "name": r.name},
                    ))
        except (InternetOffError, RequestCancelledError):
            raise
        except RiftPanelError as problem:
            self._big_note = str(problem)
        found.sort(key=lambda item: item.extra.get("date", ""), reverse=True)
        return found

    def _emit(self, signal, *values) -> None:
        try:
            if not self._stop.is_set():
                signal.emit(*values)
        except RuntimeError:
            pass  # the app is closing

    @Slot(int, object, str)
    def _on_loaded(self, number: int, found: list[Listing] | None, error: str) -> None:
        if number != self._load_id:
            return
        if found is None:
            self._state, self._error = "failed", error
        else:
            self._all, self._state = found, "ready"
            self._prefetch()
            if self._wide_applies():
                self._typing.start()  # words typed while the list was loading
        self.changed.emit()

    @Slot()
    def retry(self) -> None:
        if self._state == "failed":
            self._state = "idle"
            self.load()

    def _shown(self) -> list[dict]:
        found = search(self._all, self._query, self._source)
        if not self._source and not self._query:  # they have their own row at the top
            found = [item for item in found if item.source != METRON_SOURCE]
        if self._wide_applies() and self._wide_words == self._query.strip():
            known = {item.key for item in found}
            found += [item for item in self._wide if item.key not in known]
        return [self._card(item) for item in found]

    def _wide_applies(self) -> bool:
        return self._source in ("", CLASSIC) and len(self._query.strip()) >= 2

    def _find(self, key: str) -> Listing | None:
        return next((item for item in (*self._all, *self._wide) if item.key == key), None)

    @Slot()
    def _search_wide(self) -> None:
        words = self._query.strip()
        if not self._wide_applies() or self._state != "ready" or not self._settings.value("internet_enabled"):
            return
        if words == self._wide_words and self._wide_state in ("searching", "done"):
            return
        self._search_id += 1
        number = self._search_id
        self._wide_words, self._wide, self._wide_state, self._wide_note = words, [], "searching", ""
        self.changed.emit()

        def work() -> None:
            found, problem = [], ""
            try:
                found = self._service.search_archive(words, self._stop.is_set)
            except (InternetOffError, RequestCancelledError):
                problem = "stopped"
            except Exception as error:
                if not isinstance(error, RiftPanelError):
                    log.exception("Archive search failed")
                problem = self._message(error)
            self._emit(self._searched, number, words, found, problem)

        self._run(work, "discover-search")

    @Slot(int, str, object, str)
    def _on_searched(self, number: int, words: str, found: list[Listing], problem: str) -> None:
        if number != self._search_id:
            return
        if problem:
            self._wide_state, self._wide_note = ("" if problem == "stopped" else "failed"), "" if problem == "stopped" else problem
            if problem == "stopped":
                self._wide_words = ""
        else:
            self._wide, self._wide_state = found, "done"
            self._wide_note = (f"{len(found)} more from library scans on the Internet Archive" if found
                               else "No library scans on the Internet Archive match")
            with self._covers_lock:
                for item in found[:24]:
                    self._start_cover(item)
        self.changed.emit()

    def _featured(self) -> list[dict]:
        return [self._card(item) for item in self._all if item.source == METRON_SOURCE]

    def _card(self, item: Listing) -> dict:
        return {
            "key": item.key, "title": item.title, "cover": f"image://riftpanel/discover/{item.key}",
            "line": ", ".join(filter(None, [item.creator, str(item.year) if item.year else ""])),
            "source": item.creator if item.source == METRON_SOURCE else "Pepper&Carrot" if item.source == PEPPER
            else "Library scan" if item.extra.get("found") == "search" else "Classic comic",
            "date": item.extra.get("date", ""),
        }

    def _set_query(self, text: str) -> None:
        if text != self._query:
            self._query = text
            if self._wide_applies():
                self._typing.start()
            self.changed.emit()

    def _set_source(self, source: str) -> None:
        if source != self._source and source in ("", PEPPER, CLASSIC, METRON_SOURCE):
            self._source = source
            self._typing.start()
            self.changed.emit()

    # -- one comic --------------------------------------------------------------
    @Slot(str)
    def choose(self, key: str) -> None:
        self._chosen = self._find(key)
        self._facts = {}
        self.changed.emit()
        self.picked.emit()
        chosen = self._chosen
        if chosen is None:
            return

        def work() -> None:
            facts, error = {}, ""
            try:
                if chosen.source == METRON_SOURCE and self._metron is not None:
                    issue = self._metron.issue(int(chosen.extra["id"]), self._stop.is_set)
                    facts = {"credits": to_text(issue.credits[:6]).replace("\n", " · "),
                             "description": issue.description, "link": issue.link}
                else:
                    facts = self._service.details(chosen, self._stop.is_set)
            except (InternetOffError, RequestCancelledError):
                return
            except Exception as problem:
                error = self._message(problem)
            self._emit(self._detailed, chosen.key, facts, error)

        self._run(work, "discover-details")

    @Slot()
    def close(self) -> None:
        self._chosen = None
        self.changed.emit()

    @Slot(str, object, str)
    def _on_detailed(self, key: str, facts: dict, error: str) -> None:
        if self._chosen is not None and self._chosen.key == key:
            self._facts = {**facts, "error": error}
            self.changed.emit()

    def _detail(self) -> dict:
        item = self._chosen
        if item is None:
            return {}
        pages, size = self._facts.get("pages", 0), self._facts.get("size", 0)
        facts = [f"{pages} pages" if pages else "", f"{size / 1048576:.0f} MB download" if size else ""]
        languages = [{"text": self._languages.get(code, code), "value": code} for code in item.languages]
        languages.sort(key=lambda option: (option["value"] != "en", option["text"].casefold()))
        if item.source == METRON_SOURCE:
            # Borrow it free from a library, read or buy it, or find a shop (Find it elsewhere).
            where = [{"text": p.name, "url": p.url} for p in places(item.title, publisher=item.creator)]
            if self._facts.get("link"):
                where.append({"text": "Open on Metron", "url": self._facts["link"]})
            return {
                **self._card(item), "kind": "metron", "line": " · ".join(filter(None, [item.creator, item.extra.get("date", "")])),
                "facts": item.extra.get("name", ""), "description": self._facts.get("description", ""),
                "creators": self._facts.get("credits", ""), "where": where, "problem": self._facts.get("error", ""),
                "credit": f"{ATTRIBUTION}. Cover \u00A9 {item.creator}.", "languages": [],
            }
        return {
            **self._card(item), "kind": "free", "creator": item.creator, "year": item.year, "rights": item.rights,
            "worldwide": item.worldwide, "link": item.link, "facts": " · ".join(f for f in facts if f),
            "problem": self._facts.get("error", ""), "languages": languages,
            "credit": "Pepper&Carrot by David Revoy, CC BY 4.0" if item.source == PEPPER else "From the Internet Archive",
            "checked": item.extra.get("found") == "search",
        }

    # -- covers, asked for by the picture provider on its own thread ---------------
    def _pool(self, source: str) -> ThreadPoolExecutor:
        if source not in self._pools:
            self._pools[source] = ThreadPoolExecutor(max_workers=3, thread_name_prefix=f"cover-{source}")
        return self._pools[source]

    def _prefetch(self) -> None:
        """Start fetching covers in the order they are shown. Only the first Marvel and
        DC covers: the rest come when they are scrolled to."""
        big = [i for i in self._all if i.source == METRON_SOURCE]
        wanted = big[:16] + [i for i in self._all if i.source != METRON_SOURCE]
        with self._covers_lock:
            for item in wanted:
                self._start_cover(item)

    def _start_cover(self, item: Listing) -> Future:
        """Call with the covers lock held."""
        if item.key not in self._covers:
            self._covers[item.key] = self._pool(item.source).submit(self._fetch_cover, item)
        return self._covers[item.key]

    def cover(self, key: str) -> DecodedImage:
        with self._covers_lock:
            started = self._covers.get(key)
        if started is not None:
            try:
                return started.result(timeout=90)
            except (CancelledError, TimeoutError) as error:
                raise RiftPanelError("The cover was not fetched.") from error
            except RiftPanelError:
                with self._covers_lock:
                    self._covers.pop(key, None)  # try again next time it is shown
                raise
        item = self._find(key)
        if item is None:
            raise RiftPanelError("Unknown comic.")
        try:
            with self._covers_lock:
                started = self._start_cover(item)
            return started.result(timeout=90)
        except (CancelledError, TimeoutError, RuntimeError) as error:
            raise RiftPanelError("The cover was not fetched.") from error

    def _fetch_cover(self, item: Listing) -> DecodedImage:
        cache_key = f"discover|{item.cover_url}"
        cached = self._thumbnails.get(cache_key)
        if cached is not None:
            return cached
        if item.source == METRON_SOURCE:
            if self._metron is None or not item.cover_url:
                raise RiftPanelError("No cover.")
            data = self._metron.cover(item.cover_url, self._stop.is_set)
        else:
            data = self._service.cover(item, self._stop.is_set)
        image = self._processor.decode(data, *_COVER)
        self._thumbnails.put(cache_key, image)
        return image

    def shutdown(self) -> None:
        for pool in list(self._pools.values()):
            pool.shutdown(wait=False, cancel_futures=True)
        self._stop.set()

    state = Property(str, lambda self: self._state, notify=changed)
    error = Property(str, lambda self: self._error, notify=changed)
    query = Property(str, lambda self: self._query, _set_query, notify=changed)
    source = Property(str, lambda self: self._source, _set_source, notify=changed)
    results = Property("QVariantList", _shown, notify=changed)
    featured = Property("QVariantList", _featured, notify=changed)
    bigNote = Property(str, lambda self: self._big_note, notify=changed)
    wideState = Property(str, lambda self: self._wide_state if self._wide_applies() else "", notify=changed)
    wideNote = Property(str, lambda self: self._wide_note if self._wide_applies() and self._wide_words == self._query.strip() else "", notify=changed)
    count = Property(int, lambda self: len(self._all), notify=changed)
    detail = Property("QVariantMap", _detail, notify=changed)
    folder = Property(str, lambda self: str(self._service.folder), constant=True)
