import shutil
import threading
import time

import pytest

from riftpanel.core.application.services.download_queue import (
    ADDING, DONE, FAILED, PAUSED, QUEUED, WAITING, DownloadQueue,
)
from riftpanel.core.domain.exceptions import RiftPanelError
from riftpanel.core.domain.network import InternetOffError, RequestCancelledError


class FakeDiscover:
    """Takes ``steps`` small steps per download, so there is time to pause."""

    def __init__(self, steps=1):
        self.steps, self.started, self.fail, self.online = steps, [], set(), True
        self.gate = threading.Event()
        self.gate.set()

    def listing(self, key, cancelled):
        if key == "gone":
            raise RiftPanelError("This comic is no longer offered.")
        return key

    def fetch(self, listing, language, cancelled, progress, staging, folder):
        self.started.append(listing)
        staging.mkdir(parents=True, exist_ok=True)
        done = len(list(staging.iterdir()))  # what an earlier try saved
        for step in range(done, self.steps):
            self.gate.wait(5)
            if not self.online:
                raise InternetOffError("off")
            if cancelled():
                raise RequestCancelledError("stop")
            (staging / f"{step}.part").write_text("x")
            progress((step + 1) / self.steps, f"Step {step + 1}")
            time.sleep(0.01)
        if listing in self.fail:
            raise RiftPanelError("The download was damaged.")
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{listing}.cbz"
        path.write_text("comic")
        shutil.rmtree(staging)  # like the real one: done, so the work folder goes
        return path


class Harness:
    def __init__(self, tmp_path, discover=None, online=True):
        self.tmp, self.discover, self.online, self.ready = tmp_path, discover or FakeDiscover(), online, []
        self.queue = self.make()

    def make(self):
        return DownloadQueue(self.discover, self.tmp / "downloads.json", self.tmp / "work", lambda: self.tmp / "comics",
                             lambda: self.online, lambda job: self.ready.append(job), lambda: None)

    def state(self, job_id):
        return next((j.state for j in self.queue.jobs() if j.id == job_id), None)

    def wait_for(self, check, timeout=5):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if check():
                return
            time.sleep(0.02)
        raise AssertionError("timed out")


@pytest.fixture
def harness(tmp_path):
    h = Harness(tmp_path)
    yield h
    h.queue.shutdown()


def test_downloads_one_at_a_time_then_hands_over(harness):
    a = harness.queue.add("a", "A")
    b = harness.queue.add("b", "B", "fr")
    harness.wait_for(lambda: len(harness.ready) == 2)
    assert [j.key for j in harness.ready] == ["a", "b"] and harness.state(a.id) == ADDING
    assert harness.ready[0].path.endswith("a.cbz")
    harness.queue.added(a.id, 7)
    harness.queue.added(b.id, 0, "Could not be read")
    jobs = {j.key: j for j in harness.queue.jobs()}
    assert (jobs["a"].state, jobs["a"].comic_id) == (DONE, 7) and jobs["b"].state == FAILED
    assert not list((harness.tmp / "work").glob("*"))  # nothing left behind
    assert harness.queue.add("a", "A").id == a.id  # already there
    harness.queue.clear_finished()
    assert [j.key for j in harness.queue.jobs()] == ["b"]


def test_pause_and_resume_continue_where_they_stopped(tmp_path):
    h = Harness(tmp_path, FakeDiscover(steps=4))
    h.discover.gate.clear()
    job = h.queue.add("a", "A")
    h.wait_for(lambda: h.discover.started)
    h.queue.pause(job.id)
    h.discover.gate.set()
    h.wait_for(lambda: h.state(job.id) == PAUSED)
    saved = len(list((tmp_path / "work" / job.id).iterdir()))
    assert saved <= 1 and not h.ready
    h.queue.resume(job.id)
    h.wait_for(lambda: h.ready)
    assert len(h.discover.started) == 2
    h.queue.shutdown()


def test_cancel_forgets_everything(tmp_path):
    h = Harness(tmp_path, FakeDiscover(steps=50))
    job = h.queue.add("a", "A")
    h.wait_for(lambda: (tmp_path / "work" / job.id).exists())
    h.queue.cancel(job.id)
    h.wait_for(lambda: not (tmp_path / "work" / job.id).exists())
    assert h.queue.jobs() == [] and not h.ready
    h.queue.shutdown()


def test_internet_off_waits_and_comes_back(tmp_path):
    h = Harness(tmp_path, online=False)
    job = h.queue.add("a", "A")
    time.sleep(0.3)
    assert h.state(job.id) == QUEUED and not h.discover.started  # nothing goes online while off
    h.online = True
    h.discover.online = False
    h.wait_for(lambda: h.state(job.id) == WAITING)
    h.discover.online = True
    h.queue.wake()
    h.wait_for(lambda: h.ready)
    h.queue.shutdown()


def test_problems_are_explained(harness):
    gone = harness.queue.add("gone", "Gone")
    harness.discover.fail.add("bad")
    bad = harness.queue.add("bad", "Bad")
    harness.wait_for(lambda: harness.state(bad.id) == FAILED)
    errors = {j.key: j.error for j in harness.queue.jobs()}
    assert errors == {"gone": "This comic is no longer offered.", "bad": "The download was damaged."}
    assert harness.state(gone.id) == FAILED
    harness.queue.resume(bad.id)  # try again
    harness.discover.fail.clear()
    harness.wait_for(lambda: harness.ready)


def test_downloads_carry_on_after_a_restart(tmp_path):
    h = Harness(tmp_path, FakeDiscover(steps=40))
    running = h.queue.add("a", "A")
    paused = h.queue.add("b", "B")
    h.queue.pause(paused.id)
    h.wait_for(lambda: (tmp_path / "work" / running.id).exists())
    h.queue.shutdown()  # the app closes mid-download
    assert {j.key: j.state for j in h.queue.jobs()} == {"a": QUEUED, "b": PAUSED}
    again = Harness(tmp_path, FakeDiscover(steps=40))
    again.wait_for(lambda: again.ready)
    assert [j.key for j in again.ready] == ["a"] and again.state(paused.id) == PAUSED
    again.queue.shutdown()
    (tmp_path / "downloads.json").write_text("not json")
    assert Harness(tmp_path).queue.jobs() == []


# -- server addresses hold keys (Kavita puts its API key in every address) ---------------
KEY_URL = "http://nas:5000/api/opds/1f2e3d4c-5b6a-key-in-the-address/series/9/download"


def test_a_server_address_is_never_saved_in_plain_text(tmp_path):
    import json

    from riftpanel.core.application.services.download_sources import locked_address, server_key
    from riftpanel.core.infrastructure.secrets.secret_store import unprotect

    store = tmp_path / "downloads.json"
    queue = DownloadQueue(object(), store, tmp_path / "work", lambda: tmp_path, lambda: False,
                          lambda job: None, lambda: None)
    try:
        job = queue.add(server_key("srv1", KEY_URL, 10), "Book", "", locked_address(KEY_URL))
    finally:
        queue.shutdown()
    saved = store.read_text("utf-8")
    assert "key-in-the-address" not in saved and "nas:5000" not in saved
    assert unprotect(json.loads(saved)[0]["secret"]) == KEY_URL
    assert job.key == server_key("srv1", KEY_URL, 10)  # the same book is still recognised


def test_an_old_plain_text_address_is_locked_at_start(tmp_path):
    import json

    from riftpanel.core.application.services.download_sources import DownloadSources, server_key
    from riftpanel.core.infrastructure.secrets.secret_store import unprotect

    store = tmp_path / "downloads.json"
    store.write_text(json.dumps([{"id": "a1", "key": f"srv|srv1|10|{KEY_URL}", "title": "Book", "state": "paused"}]),
                     "utf-8")
    queue = DownloadQueue(DownloadSources(None, None), store, tmp_path / "work", lambda: tmp_path, lambda: False,
                          lambda job: None, lambda: None)
    try:
        job = queue.jobs()[0]
    finally:
        queue.shutdown()
    assert "key-in-the-address" not in store.read_text("utf-8")
    assert job.key == server_key("srv1", KEY_URL, 10) and unprotect(job.secret) == KEY_URL
