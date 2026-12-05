"""Downloads free comics one at a time, and remembers them when the app closes."""

from __future__ import annotations

import json
import logging
import os
import shutil
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from ...domain.exceptions import RiftPanelError
from ...domain.network import InternetOffError, RequestCancelledError
from .discover_service import DiscoverService

log = logging.getLogger(__name__)

# What a download can be doing.
QUEUED, DOWNLOADING, PAUSED, WAITING, ADDING, DONE, FAILED = (
    "queued", "downloading", "paused", "waiting", "adding", "done", "failed")
ACTIVE_STATES = (QUEUED, DOWNLOADING, WAITING, ADDING)


@dataclass
class Job:
    id: str
    key: str  # which free comic
    title: str
    language: str = ""
    state: str = QUEUED
    share: float = 0.0  # 0 to 1
    what: str = ""  # what is happening, for people
    error: str = ""
    path: str = ""  # the finished file
    comic_id: int = 0  # once it is in the library
    added: float = 0.0
    secret: str = ""  # an address that holds a key, locked to this Windows account


class DownloadQueue:
    """``ready`` is called on the download thread with a finished file; the app adds it
    to the library and then calls ``added``. ``changed`` is called on any thread."""

    def __init__(
        self,
        discover: DiscoverService,
        store: Path,
        staging: Path,
        folder: Callable[[], Path],
        allowed: Callable[[], bool],
        ready: Callable[[Job], None],
        changed: Callable[[], None],
    ) -> None:
        self._discover, self._store, self._staging = discover, store, staging
        self._folder, self._allowed, self._ready, self._changed = folder, allowed, ready, changed
        self._jobs: list[Job] = self._load()
        self._lock = threading.Condition()
        self._stop: dict[str, threading.Event] = {}
        self._closing = False
        self._thread = threading.Thread(target=self._work, name="downloads", daemon=True)
        self._thread.start()

    # -- remembering ------------------------------------------------------------------
    def _load(self) -> list[Job]:
        try:
            rows = json.loads(self._store.read_text("utf-8"))
        except (OSError, ValueError):
            return []
        names = {f.name for f in fields(Job)}
        jobs = []
        for row in rows if isinstance(rows, list) else []:
            try:
                job = Job(**{k: v for k, v in row.items() if k in names})
            except (TypeError, AttributeError):
                continue
            if job.state in (DOWNLOADING, WAITING):
                job.state = QUEUED  # it continues after a restart
            elif job.state == ADDING:
                job.state = QUEUED if not job.path else ADDING
            jobs.append(job)
        # Older versions saved some addresses in plain text; lock them now.
        upgrade = getattr(self._discover, "upgrade", None)
        if upgrade is not None:
            before = [asdict(j) for j in jobs]
            jobs = [upgrade(j) for j in jobs]
            if [asdict(j) for j in jobs] != before:
                self._jobs = jobs
                self._save()
        return jobs

    def _save(self) -> None:
        """Call with the lock held."""
        try:
            self._store.parent.mkdir(parents=True, exist_ok=True)
            partial = self._store.with_suffix(".tmp")
            partial.write_text(json.dumps([asdict(j) for j in self._jobs]), "utf-8")
            os.replace(partial, self._store)
        except OSError:
            log.warning("The download list could not be saved")

    def _tell(self) -> None:
        try:
            self._changed()
        except RuntimeError:
            pass  # the app is closing

    # -- what the user does -------------------------------------------------------------
    def jobs(self) -> list[Job]:
        with self._lock:
            return [Job(**asdict(j)) for j in self._jobs]

    def add(self, key: str, title: str, language: str = "", secret: str = "") -> Job:
        with self._lock:
            same = next((j for j in self._jobs if j.key == key and j.language == language and j.state != FAILED), None)
            if same is not None:
                if same.state == PAUSED:
                    same.state = QUEUED
                    self._save()
                    self._lock.notify_all()
                return same
            job = Job(uuid.uuid4().hex[:12], key, title, language, added=time.time(), secret=secret)
            self._jobs.append(job)
            self._save()
            self._lock.notify_all()
        self._tell()
        return job

    def pause(self, job_id: str) -> None:
        self._change(job_id, lambda j: j.state in (QUEUED, DOWNLOADING, WAITING), PAUSED, stop=True)

    def resume(self, job_id: str) -> None:
        self._change(job_id, lambda j: j.state in (PAUSED, FAILED, WAITING), QUEUED)

    def cancel(self, job_id: str) -> None:
        """Stop and forget a download, with anything it saved so far."""
        with self._lock:
            job = self._find(job_id)
            if job is None or job.state in (ADDING,):
                return
            self._jobs.remove(job)
            if event := self._stop.get(job_id):
                event.set()
            self._save()
        if job.state != DONE:
            shutil.rmtree(self._staging / job.id, ignore_errors=True)
        self._tell()

    def clear_finished(self) -> None:
        with self._lock:
            self._jobs = [j for j in self._jobs if j.state != DONE]
            self._save()
        self._tell()

    def wake(self) -> None:
        """The internet is back: downloads that were waiting for it go on."""
        with self._lock:
            for job in self._jobs:
                if job.state == WAITING:
                    job.state = QUEUED
            self._save()
            self._lock.notify_all()
        self._tell()

    def added(self, job_id: str, comic_id: int, error: str = "") -> None:
        with self._lock:
            job = self._find(job_id)
            if job is None:
                return
            job.state, job.comic_id, job.error = (FAILED, 0, error) if error else (DONE, comic_id, "")
            job.share, job.what = 1.0, ""
            self._save()
        self._tell()

    def pending_adds(self) -> list[Job]:
        """Finished files that were not added before the app closed."""
        with self._lock:
            return [Job(**asdict(j)) for j in self._jobs if j.state == ADDING]

    def shutdown(self) -> None:
        with self._lock:
            self._closing = True
            for event in self._stop.values():
                event.set()
            self._lock.notify_all()
        self._thread.join(5)
        with self._lock:
            for job in self._jobs:
                if job.state in (DOWNLOADING, WAITING):
                    job.state = QUEUED
            self._save()

    def _find(self, job_id: str) -> Job | None:
        return next((j for j in self._jobs if j.id == job_id), None)

    def _change(self, job_id: str, when, state: str, stop: bool = False) -> None:
        with self._lock:
            job = self._find(job_id)
            if job is None or not when(job):
                return
            job.state, job.error = state, ""
            if stop and (event := self._stop.get(job_id)):
                event.set()
            self._save()
            self._lock.notify_all()
        self._tell()

    # -- the download thread -----------------------------------------------------------------
    def _next(self) -> Job | None:
        with self._lock:
            while not self._closing:
                if self._allowed():
                    job = next((j for j in self._jobs if j.state == QUEUED), None)
                    if job is not None:
                        job.state, job.error, job.what = DOWNLOADING, "", "Starting"
                        self._stop[job.id] = threading.Event()
                        self._save()
                        return job
                self._lock.wait(1.0)
            return None

    def _work(self) -> None:
        while (job := self._next()) is not None:
            self._tell()
            stop = self._stop[job.id]
            last = [0.0]

            def progress(share: float, what: str, job=job) -> None:
                job.share, job.what = max(0.0, min(1.0, share)), what
                now = time.monotonic()
                if now - last[0] > 0.25:
                    last[0] = now
                    self._tell()

            outcome, error = DOWNLOADING, ""
            try:
                if hasattr(self._discover, "fetch_job"):  # several kinds of source
                    path = self._discover.fetch_job(job, stop.is_set, progress, self._staging / job.id, self._folder())
                else:
                    listing = self._discover.listing(job.key, stop.is_set)
                    path = self._discover.fetch(listing, job.language, stop.is_set, progress,
                                                self._staging / job.id, self._folder())
                job.path, outcome = str(path), ADDING
            except InternetOffError:
                outcome = WAITING
            except RequestCancelledError:
                outcome = PAUSED  # paused, cancelled or closing: the job itself says which
            except RiftPanelError as problem:
                outcome, error = FAILED, str(problem)
            except Exception:
                log.exception("Download failed")
                outcome, error = FAILED, "Something went wrong. Please try again."
            with self._lock:
                self._stop.pop(job.id, None)
                if job in self._jobs:
                    if outcome == PAUSED and self._closing:
                        outcome = QUEUED
                    if job.state == DOWNLOADING or outcome != PAUSED:
                        job.state, job.error = outcome, error
                    job.what = {WAITING: "Waiting for the internet", ADDING: "Adding to your library"}.get(outcome, "")
                    self._save()
            self._tell()
            if outcome == ADDING and job in self._jobs:
                self._ready(Job(**asdict(job)))
