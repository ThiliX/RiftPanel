"""Finds free comics and brings one into a CBZ file."""

from __future__ import annotations

import datetime
import hashlib
import json
import logging
import os
import shutil
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode

from ...domain.discover import (
    CLASSIC,
    CLASSICS,
    PEPPER,
    Listing,
    archive_listing,
    archive_query,
    classic_rights,
    episode_title,
    safe_file_name,
)
from ...domain.exceptions import RiftPanelError
from ...domain.network import SERVICES, DamagedDownloadError, ServiceUnavailableError
from ...infrastructure.discover.packager import comic_info, pages_in_zip, write_cbz
from .internet_service import InternetService

log = logging.getLogger(__name__)
ARCHIVE, PEPPER_SITE = (next(s for s in SERVICES if s.key == k) for k in ("archive", "peppercarrot"))
_PEPPER = "https://www.peppercarrot.com/0_sources"
_DAY = 24 * 3600
_SEARCH_FIELDS = ("identifier", "title", "creator", "date", "year", "collection", "mediatype", "scanningcenter",
                  "contributor", "sponsor", "possible-copyright-status", "access-restricted-item")
Cancelled = Callable[[], bool]
Progress = Callable[[float, str], None]  # share done 0..1, what is happening


class DiscoverService:
    def __init__(self, internet: InternetService, cache: Path, comics: Path,
                 clock: Callable[[], float] = time.time) -> None:
        self._internet, self._cache, self._comics, self._clock = internet, cache, comics, clock
        self._lock = threading.Lock()
        self._languages: dict[str, str] = {}

    @property
    def folder(self) -> Path:
        return self._comics

    # -- saved answers --------------------------------------------------------------
    def _remembered(self, name: str, url: str, service, keep: float, cancelled: Cancelled) -> Any:
        path = self._cache / (hashlib.sha256(url.encode()).hexdigest()[:24] + ".json")
        try:
            if self._clock() - path.stat().st_mtime < keep:
                return json.loads(path.read_text("utf-8"))
        except (OSError, ValueError):
            pass
        data = self._internet.json(service, url, cancelled)
        try:
            self._cache.mkdir(parents=True, exist_ok=True)
            partial = path.with_suffix(f".{threading.get_ident()}.tmp")
            partial.write_text(json.dumps(data), "utf-8")
            os.replace(partial, path)
        except OSError:
            log.info("Not remembered: %s", name)
        return data

    # -- finding ----------------------------------------------------------------------
    def listings(self, cancelled: Cancelled = lambda: False) -> list[Listing]:
        this_year = datetime.date.fromtimestamp(self._clock()).year
        found: list[Listing] = []
        for item in CLASSICS:
            rights, worldwide = classic_rights(item, this_year)
            found.append(Listing(
                f"ia-{item.identifier}", CLASSIC, item.title, item.creator, item.year, rights,
                f"https://archive.org/details/{item.identifier}",
                f"https://archive.org/services/img/{item.identifier}", worldwide,
                extra={"identifier": item.identifier},
            ))
        episodes = self._remembered("episodes", f"{_PEPPER}/episodes.json", PEPPER_SITE, _DAY, cancelled)
        if not isinstance(episodes, list):
            raise ServiceUnavailableError("Pepper&Carrot sent a list RiftPanel can't read.", 500)
        for entry in episodes:
            try:
                name, pages = str(entry["name"]), int(entry["total_pages"])
                languages = tuple(str(code) for code in entry["translated_languages"])
                parsed = episode_title(name)
            except (KeyError, TypeError, ValueError):
                continue
            if parsed is None or not 2 <= pages <= 60 or not languages:
                continue
            number, title = parsed
            language = "en" if "en" in languages else languages[0]
            found.append(Listing(
                f"pc-{number:02}", PEPPER, f"Episode {number}: {title}", "David Revoy", 0,
                "Pepper&Carrot is shared under the Creative Commons Attribution 4.0 license. "
                "You may read, copy and share it if you credit David Revoy.",
                "https://www.peppercarrot.com", self._pepper_file(name, language, "", "low-res"),
                True, languages, {"name": name, "pages": str(pages), "number": f"{number:02}"},
            ))
        return found

    def search_archive(self, words: str, cancelled: Cancelled = lambda: False) -> list[Listing]:
        """Library scans on the Internet Archive that pass every copyright check."""
        this_year = datetime.date.fromtimestamp(self._clock()).year
        query = archive_query(words, this_year)
        if not query:
            return []
        url = "https://archive.org/advancedsearch.php?" + urlencode(
            [("q", query), *(("fl[]", f) for f in _SEARCH_FIELDS), ("rows", "60"), ("sort[]", "downloads desc"),
             ("output", "json")])
        data = self._remembered("search", url, ARCHIVE, _DAY, cancelled)
        try:
            docs = data["response"]["docs"]
        except (KeyError, TypeError) as error:
            raise ServiceUnavailableError("The Internet Archive sent search results RiftPanel can't read.", 500) from error
        found: dict[str, Listing] = {}
        for doc in docs if isinstance(docs, list) else []:
            listing = archive_listing(doc, this_year) if isinstance(doc, dict) else None
            if listing is not None:
                found.setdefault(listing.key, listing)
        return list(found.values())

    def language_names(self, cancelled: Cancelled = lambda: False) -> dict[str, str]:
        if not self._languages:
            data = self._remembered("languages", f"{_PEPPER}/langs.json", PEPPER_SITE, 7 * _DAY, cancelled)
            if isinstance(data, dict):
                self._languages = {str(k): str(v.get("name", k)) for k, v in data.items() if isinstance(v, dict)}
        return self._languages

    @staticmethod
    def _pepper_file(name: str, language: str, page: str, size: str) -> str:
        number = name[2:4] if name[4:5] == "_" else name[2:5]
        return f"{_PEPPER}/{name}/{size}/{language}_Pepper-and-Carrot_by-David-Revoy_E{number}{page}.jpg"

    def cover(self, listing: Listing, cancelled: Cancelled = lambda: False) -> bytes:
        service = ARCHIVE if listing.source == CLASSIC else PEPPER_SITE
        return self._internet.picture(service, listing.cover_url, cancelled)

    def details(self, listing: Listing, cancelled: Cancelled = lambda: False) -> dict[str, Any]:
        """Facts worth knowing before downloading."""
        if listing.source == PEPPER:
            return {"pages": int(listing.extra["pages"]) - 1, "size": 0}
        if listing.extra.get("found") == "search":
            self._searched(listing.extra["identifier"], cancelled)  # its own record must agree
        scan = self._scan_file(listing, cancelled)
        return {"pages": int(scan["pages"] or 0), "size": int(scan["size"])}

    def _scan_file(self, listing: Listing, cancelled: Cancelled) -> dict[str, Any]:
        identifier = listing.extra["identifier"]
        data = self._remembered("scan", f"https://archive.org/metadata/{quote(identifier)}", ARCHIVE, 7 * _DAY, cancelled)
        try:
            files = [f for f in data["files"] if f.get("format") == "Single Page Processed JP2 ZIP"]
            best = min(files, key=lambda f: int(f["size"]))
            name, size, sha1 = str(best["name"]), int(best["size"]), str(best["sha1"])
        except (KeyError, TypeError, ValueError) as error:
            raise ServiceUnavailableError("The Internet Archive no longer offers this comic's pages.", 404) from error
        if "/" in name or "\\" in name or len(sha1) != 40:
            raise ServiceUnavailableError("The Internet Archive sent something unexpected.", 500)
        pages = data.get("metadata", {}).get("imagecount", 0)
        return {"name": name, "size": size, "sha1": sha1, "pages": int(pages) if str(pages).isdigit() else 0}

    # -- bringing it home ------------------------------------------------------------------
    def listing(self, key: str, cancelled: Cancelled = lambda: False) -> Listing:
        identifier = key[3:] if key.startswith("ia-") else ""
        if identifier and all(item.identifier != identifier for item in CLASSICS):
            return self._searched(identifier, cancelled)
        found = next((item for item in self.listings(cancelled) if item.key == key), None)
        if found is None:
            raise RiftPanelError("This comic is no longer offered.")
        return found

    def _searched(self, identifier: str, cancelled: Cancelled) -> Listing:
        """A search result, checked again from the item's own record, so a download
        continued after a restart is held to the same rules."""
        data = self._remembered("scan", f"https://archive.org/metadata/{quote(identifier)}", ARCHIVE, 7 * _DAY, cancelled)
        meta = data.get("metadata") if isinstance(data, dict) else None
        this_year = datetime.date.fromtimestamp(self._clock()).year
        listing = archive_listing(meta, this_year) if isinstance(meta, dict) else None
        if listing is None or listing.extra["identifier"] != identifier:
            raise RiftPanelError("This comic doesn't pass RiftPanel's copyright checks, so it can't be downloaded.")
        return listing

    def target(self, listing: Listing, language: str = "", folder: Path | None = None) -> Path:
        title = listing.title if listing.source == CLASSIC else f"Pepper&Carrot {listing.title}"
        if language and language != "en":
            title += f" ({language})"
        if listing.year:
            title += f" ({listing.year})"
        return (folder or self._comics) / f"{safe_file_name(title)}.cbz"

    def fetch(self, listing: Listing, language: str = "", cancelled: Cancelled = lambda: False,
              progress: Progress = lambda share, what: None, staging: Path | None = None,
              folder: Path | None = None) -> Path:
        """Bring a comic home. Work done in ``staging`` is kept, so a stopped download can continue."""
        target = self.target(listing, language, folder)
        if target.exists():
            return target
        target.parent.mkdir(parents=True, exist_ok=True)
        staging = staging or self._cache / f"work-{safe_file_name(listing.key)}"
        staging.mkdir(parents=True, exist_ok=True)
        if listing.source == PEPPER:
            path = self._fetch_pepper(listing, language or "en", target, staging, cancelled, progress)
        else:
            path = self._fetch_classic(listing, target, staging, cancelled, progress)
        shutil.rmtree(staging, ignore_errors=True)
        return path

    def _fetch_pepper(self, listing: Listing, language: str, target: Path, staging: Path, cancelled: Cancelled,
                      progress: Progress) -> Path:
        if language not in listing.languages:
            raise RiftPanelError("This episode is not available in that language.")
        name, total = listing.extra["name"], int(listing.extra["pages"])
        story = range(1, total)  # page 0 is a title strip, the last one a closing bar
        for done, page in enumerate(story):
            saved = staging / f"{language}-{page:02}.jpg"
            progress(done / len(story), f"Page {done + 1} of {len(story)}")
            if saved.exists():
                continue  # fetched before a pause
            data = self._internet.picture(PEPPER_SITE, self._pepper_file(name, language, f"P{page:02}", "hi-res"), cancelled)
            partial = saved.with_suffix(".part")
            partial.write_bytes(data)
            os.replace(partial, saved)
        progress(1.0, "Saving")
        info = comic_info(
            f"Pepper&Carrot, {listing.title}", "David Revoy", 0,
            "Pepper&Carrot by David Revoy, licensed under Creative Commons Attribution 4.0 "
            "(https://creativecommons.org/licenses/by/4.0/). Downloaded from www.peppercarrot.com.",
            listing.link, Series="Pepper&Carrot", Number=str(int(listing.extra["number"])), LanguageISO=language,
        )
        pages = (( staging / f"{language}-{page:02}.jpg").read_bytes() for page in story)
        return write_cbz(target, pages, info, cancelled)

    def _fetch_classic(self, listing: Listing, target: Path, staging: Path, cancelled: Cancelled,
                       progress: Progress) -> Path:
        scan = self._scan_file(listing, cancelled)
        identifier = listing.extra["identifier"]
        scan_zip = staging / "scan.zip"
        if not scan_zip.exists():
            self._internet.download(
                ARCHIVE, f"https://archive.org/download/{quote(identifier)}/{quote(scan['name'])}", scan_zip,
                scan["size"], scan["sha1"], cancelled,
                lambda done, total: progress(0.8 * done / max(1, scan["size"]), "Downloading"), resume=True,
            )
        count, pages = pages_in_zip(scan_zip)
        if not count:
            scan_zip.unlink(missing_ok=True)
            raise DamagedDownloadError("This download has no pages.")
        info = comic_info(listing.title, listing.creator, listing.year, listing.rights + " From the Internet Archive.",
                          listing.link)
        return write_cbz(target, pages, info, cancelled,
                         lambda done: progress(0.8 + 0.2 * done / count, f"Preparing page {done} of {count}"))
