"""Looks comics up on Metron with the user's own token."""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import threading
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from ...domain.exceptions import RiftPanelError
from ...domain.metron import Candidate, IssueFacts, Release, candidates, issue_facts, releases
from ...domain.network import SERVICES, ServiceUnavailableError
from .internet_service import InternetService

METRON = next(s for s in SERVICES if s.key == "metron")
COVERS = next(s for s in SERVICES if s.key == "metron-covers")
_API = "https://metron.cloud/api"
_WEEK = 7 * 24 * 3600
_NEW = 6 * 3600  # new releases change during the week
Cancelled = Callable[[], bool]


class MissingTokenError(RiftPanelError):
    """No Metron token has been saved."""


class MetronService:
    def __init__(self, internet: InternetService, token: Callable[[], str | None], cache: Path,
                 clock: Callable[[], float] = time.time) -> None:
        self._internet, self._token, self._cache, self._clock = internet, token, cache, clock

    def _ask(self, path: str, query: Mapping[str, str | int], cancelled: Cancelled, remember: bool = True,
             token: str | None = None, keep: float = _WEEK) -> Any:
        url = f"{_API}/{path}/" + (f"?{urlencode(query)}" if query else "")
        saved = self._cache / (hashlib.sha256(url.encode()).hexdigest()[:24] + ".json")
        if remember:
            try:
                if self._clock() - saved.stat().st_mtime < keep:
                    return json.loads(saved.read_text("utf-8"))
            except (OSError, ValueError):
                pass
        token = token or self._token()
        if not token:
            raise MissingTokenError("Add your Metron token in Settings, under Internet.")
        try:
            data, headers = self._internet.json_with_headers(
                METRON, url, cancelled, {"Authorization": f"Bearer {token}"})
        except ServiceUnavailableError as error:
            if error.status == 401:
                raise ServiceUnavailableError("Metron did not accept your token. Check it in Settings.", 401) from error
            if error.status == 429 and error.retry_after and error.retry_after > 3600:
                raise ServiceUnavailableError("You've used Metron's daily limit. Please try again tomorrow.", 429) from error
            raise
        self._respect(headers)
        if remember:
            try:
                self._cache.mkdir(parents=True, exist_ok=True)
                partial = saved.with_suffix(f".{threading.get_ident()}.tmp")
                partial.write_text(json.dumps(data), "utf-8")
                os.replace(partial, saved)
            except OSError:
                pass
        return data

    def _respect(self, headers: Mapping[str, str]) -> None:
        """Metron says how many requests are left. Wait before it has to refuse."""
        for kind in ("burst", "sustained"):
            try:
                left = int(headers[f"x-ratelimit-{kind}-remaining"])
                reset = float(headers[f"x-ratelimit-{kind}-reset"])
            except (KeyError, ValueError):
                continue
            if left <= 0:
                self._internet.hold(METRON, max(1.0, reset - self._clock()))

    # -- what the app uses ---------------------------------------------------------
    def check(self, token: str, cancelled: Cancelled = lambda: False) -> None:
        """Raise unless Metron accepts ``token``."""
        self._ask("publisher", {"name": "Marvel"}, cancelled, remember=False, token=token)

    def search(self, series: str, number: str, year: str = "", cancelled: Cancelled = lambda: False) -> list[Candidate]:
        series, number, year = " ".join(series.split())[:120], number.strip()[:20], year.strip()[:4]
        if not series:
            raise RiftPanelError("Type the series name to search for.")
        query: dict[str, str] = {"series_name": series}
        if number:
            query["number"] = number
        if year.isdigit() and len(year) == 4:
            query["cover_year"] = year
        return candidates(self._ask("issue", query, cancelled))[:50]

    def new_releases(self, publisher: str, cancelled: Cancelled = lambda: False) -> list[Release]:
        """Issues from ``publisher`` out in the last three weeks or the coming one."""
        today = datetime.date.fromtimestamp(self._clock())
        query = {"publisher_name": publisher,
                 "store_date_range_after": (today - datetime.timedelta(days=21)).isoformat(),
                 "store_date_range_before": (today + datetime.timedelta(days=7)).isoformat()}
        found = releases(self._ask("issue", query, cancelled, keep=_NEW))
        found.sort(key=lambda r: (r.store_date, r.series), reverse=True)
        return found[:40]

    def cover(self, url: str, cancelled: Cancelled = lambda: False) -> bytes:
        """A cover picture, from Metron's picture server. The token is never sent with it,
        and pictures don't count against Metron's limit for comic details."""
        return self._internet.picture(COVERS, url, cancelled)

    def issue(self, issue_id: int, cancelled: Cancelled = lambda: False) -> IssueFacts:
        facts = issue_facts(self._ask(f"issue/{int(issue_id)}", {}, cancelled))
        if facts is None:
            raise ServiceUnavailableError("Metron sent an answer RiftPanel can't read.", 500)
        return facts
