"""The only way to the internet: switched on by the user, paced, limited and checked."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import threading
import time
from collections import deque
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from ...domain.network import (
    MEGABYTE,
    DamagedDownloadError,
    InternetOffError,
    RequestCancelledError,
    Service,
    ServiceUnavailableError,
    TooLargeError,
)
from ..ports.http_client import Answer, HttpTransport, Progress

log = logging.getLogger(__name__)
_TRIES = 3
_LONGEST_WAIT = 30.0
_SPARE_DISK = 200 * MEGABYTE


class Pace:
    """Keeps requests to one service below its limit."""

    def __init__(self, per_minute: int, clock: Callable[[], float] = time.monotonic) -> None:
        self._per_minute, self._clock = per_minute, clock
        self._sent: deque[float] = deque()
        self._not_before = 0.0
        self._lock = threading.Lock()

    def take(self) -> float:
        """Claim a place now and return 0, or return how long to wait first."""
        with self._lock:
            now = self._clock()
            while self._sent and now - self._sent[0] >= 60:
                self._sent.popleft()
            wait = self._not_before - now
            if len(self._sent) >= self._per_minute:
                wait = max(wait, 60 - (now - self._sent[0]))
            if wait > 0:
                return wait
            self._sent.append(now)
            return 0.0

    def hold(self, seconds: float) -> None:
        with self._lock:
            self._not_before = max(self._not_before, self._clock() + seconds)


class InternetService:
    def __init__(
        self,
        transport: HttpTransport,
        allowed: Callable[[], bool],
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._transport, self._allowed, self._sleep, self._clock = transport, allowed, sleep, clock
        self._paces: dict[str, Pace] = {}
        self._lock = threading.Lock()
        self._closing = threading.Event()

    def shutdown(self) -> None:
        self._closing.set()

    # -- asking -----------------------------------------------------------------
    def text(self, service: Service, url: str, cancelled: Callable[[], bool] = lambda: False,
             headers: Mapping[str, str] | None = None) -> str:
        return self._ask(service, url, service.max_answer, cancelled, headers).body.decode("utf-8", "replace")

    def json(self, service: Service, url: str, cancelled: Callable[[], bool] = lambda: False,
             headers: Mapping[str, str] | None = None) -> Any:
        return self.json_with_headers(service, url, cancelled, headers)[0]

    def json_with_headers(self, service: Service, url: str, cancelled: Callable[[], bool] = lambda: False,
                          headers: Mapping[str, str] | None = None) -> tuple[Any, Mapping[str, str]]:
        answer = self._ask(service, url, service.max_answer, cancelled, headers)
        try:
            return json.loads(answer.body.decode("utf-8", "replace")), answer.headers
        except (ValueError, RecursionError) as error:
            raise ServiceUnavailableError(f"{service.name} sent an answer RiftPanel can't read.", 500) from error

    def send(self, service: Service, url: str, method: str, body: Any,
             cancelled: Callable[[], bool] = lambda: False, headers: Mapping[str, str] | None = None) -> Any:
        """Send JSON (POST or PATCH) and return the JSON answer, or None when there is none."""
        payload = json.dumps(body).encode()
        attempt = 0
        while True:
            try:
                answer = self._once(service, url, service.max_answer, cancelled, headers, method=method, payload=payload)
                break
            except ServiceUnavailableError as error:
                self._wait_to_retry(service, error, attempt, cancelled)
                attempt += 1
        if not answer.body.strip():
            return None
        try:
            return json.loads(answer.body.decode("utf-8", "replace"))
        except (ValueError, RecursionError):
            return None

    def hold(self, service: Service, seconds: float) -> None:
        """The service asked for a break: no requests to it until then."""
        self._pace(service).hold(min(seconds, 24 * 3600))

    def picture(self, service: Service, url: str, cancelled: Callable[[], bool] = lambda: False,
                headers: Mapping[str, str] | None = None) -> bytes:
        return self._ask(service, url, service.max_answer, cancelled, headers).body

    def download(
        self,
        service: Service,
        url: str,
        target: Path,
        size: int = 0,
        sha1: str = "",
        cancelled: Callable[[], bool] = lambda: False,
        progress: Progress = lambda done, total: None,
        resume: bool = False,
        headers: Mapping[str, str] | None = None,
    ) -> Path:
        """Save a file. It appears under its name only when complete and correct.

        With ``resume``, an unfinished part is kept when the download stops, and the
        next try asks only for the rest. A damaged file is always thrown away.
        """
        limit = min(service.max_download, size) if size else service.max_download
        target.parent.mkdir(parents=True, exist_ok=True)
        if size > service.max_download:
            raise TooLargeError("This comic is too large to download.")
        if size and shutil.disk_usage(target.parent).free < size + _SPARE_DISK:
            raise TooLargeError("There is not enough free space for this comic.")
        partial = target.with_name(target.name + ".part")
        keep = False
        try:
            for attempt in range(_TRIES):
                have = partial.stat().st_size if resume and partial.exists() else 0
                if size and have > size:
                    have = 0
                digest, written = hashlib.sha1(usedforsecurity=False), have
                if have:
                    with partial.open("rb") as old:
                        while chunk := old.read(4 * MEGABYTE):
                            digest.update(chunk)
                try:
                    with partial.open("ab" if have else "wb") as file:
                        def write(data: bytes) -> None:
                            nonlocal written
                            file.write(data)
                            digest.update(data)
                            written += len(data)
                            if not size and written % (64 * MEGABYTE) < len(data):
                                if shutil.disk_usage(target.parent).free < _SPARE_DISK:
                                    raise TooLargeError("There is not enough free space for this comic.")

                        if have and size and have == size:
                            break  # it was already complete
                        asked = {**(headers or {}), **({"Range": f"bytes={have}-"} if have else {})}
                        answer = self._once(service, url, limit - have, cancelled, asked, write,
                                            lambda done, total: progress(have + done, size or total))
                        if have and answer.status != 206:
                            raise ServiceUnavailableError("The download has to start again.", 503)  # no resuming here
                        if have and not answer.headers.get("content-range", "").startswith(f"bytes {have}-"):
                            raise ServiceUnavailableError("The download has to start again.", 503)
                    break
                except TooLargeError:
                    if not have:
                        raise
                    partial.unlink(missing_ok=True)  # it sent the whole file again: start over
                except ServiceUnavailableError as error:
                    if have:
                        partial.unlink(missing_ok=True)  # start clean next time
                    self._wait_to_retry(service, error, attempt, cancelled)
            if (size and written != size) or (sha1 and digest.hexdigest() != sha1.lower()):
                raise DamagedDownloadError("The download was damaged on the way. Please try again.")
            os.replace(partial, target)
            return target
        except (RequestCancelledError, InternetOffError, ServiceUnavailableError):
            keep = resume  # stopped, not damaged: the next try can continue
            raise
        except OSError as error:
            raise ServiceUnavailableError("The comic could not be saved on this PC.", 400) from error
        finally:
            if not keep:
                partial.unlink(missing_ok=True)

    # -- one request at a time ------------------------------------------------------
    def _ask(self, service: Service, url: str, limit: int, cancelled: Callable[[], bool],
             headers: Mapping[str, str] | None) -> Answer:
        attempt = 0
        while True:
            try:
                return self._once(service, url, limit, cancelled, headers)
            except ServiceUnavailableError as error:
                self._wait_to_retry(service, error, attempt, cancelled)
                attempt += 1

    def _wait_to_retry(self, service: Service, error: ServiceUnavailableError, attempt: int,
                       cancelled: Callable[[], bool]) -> None:
        wait = error.retry_after if error.retry_after is not None else 1.5 * 2**attempt
        if error.status == 429 or error.retry_after is not None:
            self._pace(service).hold(min(wait, 3600))
        if not error.temporary or attempt + 1 >= _TRIES or wait > _LONGEST_WAIT:
            raise error
        self._pause(wait, cancelled)

    def _once(
        self,
        service: Service,
        url: str,
        limit: int,
        cancelled: Callable[[], bool],
        headers: Mapping[str, str] | None,
        write: Callable[[bytes], None] | None = None,
        progress: Progress = lambda done, total: None,
        method: str = "GET",
        payload: bytes = b"",
    ) -> Answer:
        pace = self._pace(service)
        self._check(cancelled)
        while wait := pace.take():
            if wait > 90:
                raise ServiceUnavailableError(f"{service.name} is busy. Please try again later.", 429, wait)
            self._pause(wait, cancelled)
        stopped = lambda: cancelled() or self._closing.is_set() or not self._allowed()  # noqa: E731
        try:
            if method == "GET":
                answer = self._transport.get(service, url, headers or {}, limit, stopped, write, progress)
            else:
                answer = self._transport.send(service, url, method, payload, headers or {}, limit, stopped)
        except RequestCancelledError:
            self._check(cancelled)  # says why
            raise
        self._check(cancelled)
        if not 200 <= answer.status < 300:
            raise ServiceUnavailableError(
                {404: f"{service.name} no longer has this.", 429: f"{service.name} is busy. Please try again later.",
                 401: f"{service.name} did not accept your key.", 403: f"{service.name} refused this request."}
                .get(answer.status, f"{service.name} is having problems. Please try again later."),
                answer.status, _retry_after(answer),
            )
        return answer

    def _pace(self, service: Service) -> Pace:
        with self._lock:
            return self._paces.setdefault(service.key, Pace(service.requests_per_minute, self._clock))

    def _check(self, cancelled: Callable[[], bool]) -> None:
        if not self._allowed():
            raise InternetOffError("Internet use is switched off in Settings.")
        if cancelled() or self._closing.is_set():
            raise RequestCancelledError("Cancelled.")

    def _pause(self, seconds: float, cancelled: Callable[[], bool]) -> None:
        end = self._clock() + seconds
        while (left := end - self._clock()) > 0:
            self._check(cancelled)
            self._sleep(min(0.1, left))
        self._check(cancelled)


def _retry_after(answer: Answer) -> float | None:
    try:
        return max(0.0, float(answer.headers["retry-after"]))
    except (KeyError, ValueError):  # missing, or a date, which is rare
        return None
