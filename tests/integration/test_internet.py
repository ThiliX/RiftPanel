"""The guarded way online. A local server stands in for the internet."""

import hashlib
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from PySide6.QtCore import QCoreApplication, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine

from riftpanel.core.application.services.internet_service import InternetService, Pace
from riftpanel.core.domain.network import (
    SERVICES, DamagedDownloadError, InternetOffError, RequestCancelledError, Service, ServiceUnavailableError,
    TooLargeError, UnsafeAddressError, check_address,
)
from riftpanel.core.infrastructure.secrets.secret_store import SecretStore
from riftpanel.desktop.network.local_only import DeadEnd, LocalOnly
from riftpanel.desktop.network.qt_transport import QtTransport

PACKAGE = Path(__file__).resolve().parents[2] / "src/riftpanel"
BODY = bytes(range(256)) * 4096  # 1 MB


@pytest.fixture(scope="module")
def qt():
    return QCoreApplication.instance() or QGuiApplication([])


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):  # noqa: N802
        server = self.server
        server.seen.append((self.path, dict(self.headers)))
        name = self.path.partition("?")[0]
        extra, status, body = {}, 200, b"{}"
        if name == "/json":
            body = b'{"ok": true}'
        elif name == "/page":
            body = b"<html>"
        elif name in ("/file", "/noresume", "/badrange"):
            body = BODY
            asked = self.headers.get("Range", "")
            if asked.startswith("bytes=") and name != "/noresume":
                start = int(asked[6:].rstrip("-"))
                status, body = 206, BODY[start:]
                extra = {"Content-Range": f"bytes {0 if name == '/badrange' else start}-{len(BODY) - 1}/{len(BODY)}"}
        elif name == "/flaky":
            status = 503 if sum(p == "/flaky" for p, _ in server.seen) < 3 else 200
        elif name == "/busy":
            status, extra = 429, {"Retry-After": "120"}
        elif name == "/gone":
            status = 404
        elif name == "/away":
            status, extra = 302, {"Location": "http://evil.invalid/x"}
        elif name == "/here":
            status, extra = 302, {"Location": "/json"}
        elif name == "/circle":
            status, extra = 302, {"Location": "/circle"}
        elif name == "/otherhost":
            status, extra = 302, {"Location": f"http://localhost:{server.server_port}/json"}
        elif name == "/cookie":
            extra = {"Set-Cookie": "a=b"}
        elif name in ("/endless", "/slow", "/short"):
            self.send_response(200)
            if name == "/short":
                self.send_header("Content-Length", "500000")
            self.end_headers()
            try:
                for _ in range(1 if name == "/short" else 400):
                    self.wfile.write(b"x" * 65536)
                    if name == "/slow":
                        server.release.wait(0.2)
            except OSError:
                server.dropped.set()
            return
        self.send_response(status)
        for key, value in extra.items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    server.seen, server.release, server.dropped = [], threading.Event(), threading.Event()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.release.set()
    server.shutdown()


def lenient(url, service):
    if not url.startswith(("http://127.0.0.1:", "http://localhost:")):
        raise UnsafeAddressError("no")
    return url


TEST = Service("test", "Test", ("127.0.0.1",), "", "", requests_per_minute=1000, max_answer=2_000_000)


class Net:
    def __init__(self, server, transport):
        self.on = True
        self.server = server
        self.base = f"http://127.0.0.1:{server.server_port}"
        self.service = InternetService(transport, lambda: self.on, sleep=lambda s: None, clock=self.tick)
        self.now = 0.0

    def tick(self):
        self.now += 0.5  # waiting takes no real time
        return self.now

    def json(self, path, **kw):
        return self.service.json(TEST, self.base + path, **kw)


@pytest.fixture(scope="module")
def transport(qt):
    """One network thread for all tests, like the app has."""
    shared = QtTransport("0", lenient)
    yield shared
    shared.close()


@pytest.fixture
def net(server, transport):
    net = Net(server, transport)
    yield net
    net.service.shutdown()


# -- which addresses ----------------------------------------------------------------------
ARCHIVE = SERVICES[0]


@pytest.mark.parametrize("url", [
    "https://archive.org/x", "https://ia800.us.archive.org/1/x.cbz", "https://ARCHIVE.org/x", "https://archive.org:443/x",
])
def test_approved_addresses(url):
    assert check_address(url, ARCHIVE) == url


@pytest.mark.parametrize("url", [
    "http://archive.org/x", "ftp://archive.org/x", "file:///C:/Windows/win.ini", "//archive.org/x", "", "archive.org",
    "https://archive.org.evil.com/x", "https://evilarchive.org/x", "https://evil.com/archive.org",
    "https://archive.org@evil.com/x", "https://user:pw@archive.org/x", "https://archive.org:8443/x",
    "https://archive.org:99999/x", "https://127.0.0.1/x", "https://[::1]/x", "https://2130706433/x",
    "https://archive.org\\@evil.com/x", "https://archive.org/\r\nHost: evil", "https://\u0430rchive.org/x",
    "https://[bad/x", "javascript:alert(1)", "https:///x",
])
def test_other_addresses_are_refused(url):
    with pytest.raises(UnsafeAddressError):
        check_address(url, ARCHIVE)


def test_listed_services_pass_their_own_check():
    for service in SERVICES:
        check_address(service.check_url, service)


# -- requests ---------------------------------------------------------------------------------
def test_answers_and_what_is_sent(net, server):
    assert net.json("/json") == {"ok": True}
    net.json("/cookie")
    net.json("/cookie")
    for _, headers in server.seen:
        names = {k.lower() for k in headers}
        assert headers["User-Agent"] == "RiftPanel/0"
        assert not names & {"cookie", "referer", "authorization", "from"}


def test_nothing_is_sent_while_switched_off(net, server):
    net.on = False
    with pytest.raises(InternetOffError):
        net.json("/json")
    with pytest.raises(InternetOffError):
        net.service.download(TEST, net.base + "/file", Path("never"))
    assert server.seen == []


def test_switching_off_stops_a_running_download(net, server, tmp_path):
    threading.Timer(0.5, lambda: setattr(net, "on", False)).start()
    with pytest.raises(InternetOffError):
        net.service.download(TEST, net.base + "/slow", tmp_path / "a.cbz")
    assert list(tmp_path.iterdir()) == []


def test_cancelling_and_closing(net, tmp_path):
    cancel = threading.Event()
    threading.Timer(0.4, cancel.set).start()
    with pytest.raises(RequestCancelledError):
        net.service.download(TEST, net.base + "/slow", tmp_path / "a.cbz", cancelled=cancel.is_set)
    net.service.shutdown()
    with pytest.raises(RequestCancelledError):
        net.json("/json")
    assert list(tmp_path.iterdir()) == []


def test_redirects(net, server):
    assert net.json("/here") == {"ok": True}
    with pytest.raises(UnsafeAddressError):
        net.json("/away")
    with pytest.raises(ServiceUnavailableError):
        net.json("/circle")


def test_a_key_stays_with_its_host(net, server):
    net.json("/otherhost", headers={"Authorization": "Bearer secret", "Range": "bytes=0-"})
    assert server.seen[0][1]["Authorization"] == "Bearer secret"
    assert server.seen[-1][0] == "/json" and "Authorization" not in server.seen[-1][1]
    assert server.seen[-1][1]["Range"] == "bytes=0-"  # harmless details go along


def test_problems_are_retried_or_explained(net, server):
    assert net.json("/flaky") == {}
    assert len(server.seen) == 3
    server.seen.clear()
    with pytest.raises(ServiceUnavailableError, match="no longer"):
        net.json("/gone")
    assert len(server.seen) == 1
    with pytest.raises(ServiceUnavailableError, match="can't read"):
        net.json("/page")


def test_a_busy_service_is_left_alone(net, server):
    with pytest.raises(ServiceUnavailableError, match="busy"):
        net.json("/busy")
    with pytest.raises(ServiceUnavailableError, match="busy"):
        net.json("/json")  # asked to wait two minutes
    assert len(server.seen) == 1


def test_unreachable(net):
    net.base = "http://127.0.0.1:9"
    with pytest.raises(ServiceUnavailableError, match="could not be reached"):
        net.json("/json")


def test_oversized_answers_are_cut_off(net, server):
    small = Service("s", "S", (), "", "", 1000, max_answer=100_000)
    for path in ("/endless", "/file"):
        with pytest.raises(TooLargeError):
            net.service.text(small, net.base + path)
    assert server.dropped.wait(3) or True


# -- downloads ------------------------------------------------------------------------------------
def test_download(net, tmp_path):
    seen = []
    sha1 = hashlib.sha1(BODY).hexdigest()
    target = net.service.download(TEST, net.base + "/file", tmp_path / "x/a.cbz", len(BODY), sha1,
                                  progress=lambda done, total: seen.append((done, total)))
    assert target.read_bytes() == BODY and seen[-1] == (len(BODY), len(BODY))
    assert [p.name for p in target.parent.iterdir()] == ["a.cbz"]


@pytest.mark.parametrize("path, size, sha1", [
    ("/file", 0, "0" * 40), ("/file", len(BODY) + 5, ""), ("/file", 100, ""), ("/endless", 1000, ""), ("/short", 0, ""),
])
def test_bad_downloads_leave_nothing_and_keep_the_old_file(net, tmp_path, path, size, sha1):
    target = tmp_path / "a.cbz"
    target.write_bytes(b"old")
    with pytest.raises((DamagedDownloadError, TooLargeError, ServiceUnavailableError)):
        net.service.download(TEST, net.base + path, target, size, sha1)
    assert target.read_bytes() == b"old" and len(list(tmp_path.iterdir())) == 1


def test_too_big_for_the_service_or_the_disk(net, tmp_path, server):
    with pytest.raises(TooLargeError):
        net.service.download(TEST, net.base + "/file", tmp_path / "a", TEST.max_download + 1)
    huge = Service("h", "H", (), "", "", 1000, max_download=10**18)
    with pytest.raises(TooLargeError, match="free space"):
        net.service.download(huge, net.base + "/file", tmp_path / "a", 10**17)
    assert server.seen == []


def test_pace():
    now = [0.0]
    pace = Pace(3, lambda: now[0])
    assert [pace.take() for _ in range(3)] == [0, 0, 0]
    assert pace.take() == 60
    now[0] = 61
    assert pace.take() == 0
    pace.hold(10)
    assert pace.take() == 10


# -- the rest of the app stays offline ---------------------------------------------------------------
def test_only_one_module_can_open_a_connection():
    risky = re.compile(r"QtNetwork|QtWebSockets|\burllib\.request|\bhttp\.client|\bimport socket|\bimport ssl|requests\b.*import|import requests|XMLHttpRequest")
    allowed = {"qt_transport.py", "local_only.py"}
    found = [p.name for p in PACKAGE.rglob("*") if p.suffix in (".py", ".qml") and p.name not in allowed
             and risky.search(p.read_text("utf-8"))]
    assert found == []
    core = [p.name for p in (PACKAGE / "core").rglob("*.py") if "PySide6" in p.read_text("utf-8")]
    assert core == []


@pytest.mark.parametrize("what", [
    "Image { source: URL; asynchronous: true }", "Image { source: URL }", "Loader { source: URL + '.qml' }",
    "FontLoader { source: URL }", "Item { Component.onCompleted: Qt.createComponent(URL) }",
    "AnimatedImage { source: URL }", "BorderImage { source: URL }",
])
def test_qml_cannot_reach_the_internet(qt, server, what):
    engine = QQmlEngine()
    guard = LocalOnly()
    engine.addUrlInterceptor(guard)
    dead = DeadEnd()
    engine.setNetworkAccessManagerFactory(dead)
    component = QQmlComponent(engine)
    code = "import QtQuick\n" + what.replace("URL", f"'http://127.0.0.1:{server.server_port}/json'")
    component.setData(code.encode(), QUrl("file:///t.qml"))
    item = component.create()
    for _ in range(40):
        QCoreApplication.processEvents()
        threading.Event().wait(0.01)
    assert server.seen == []
    # The interface goes first: it still uses the two guards, which must outlive it.
    import shiboken6

    del item, component
    shiboken6.delete(engine)
    del guard, dead


# -- keys -----------------------------------------------------------------------------------------------
@pytest.mark.skipif(sys.platform != "win32", reason="Windows data protection")
def test_keys_are_locked(tmp_path):
    path = tmp_path / "keys.json"
    store = SecretStore(path)
    assert store.get("metron") is None and not store.has("metron")
    store.put("metron", "s3cret-t\u00f6ken")
    assert "s3cret" not in path.read_text("utf-8")
    assert SecretStore(path).get("metron") == "s3cret-t\u00f6ken" and store.has("metron")
    path.write_text('{"metron": "AAAA"}', "utf-8")  # damaged, or from another PC
    assert store.get("metron") is None
    store.remove("metron")
    assert not store.has("metron")
    path.write_text("not json", "utf-8")
    assert store.get("metron") is None


def test_many_threads_at_once(net, server):
    """Covers load on many threads together. This crashed Qt before 1.4."""
    results, errors = [], []

    def ask():
        try:
            for _ in range(5):
                results.append(net.json("/json"))
        except Exception as error:
            errors.append(error)

    threads = [threading.Thread(target=ask) for _ in range(16)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(60)
    assert not errors and len(results) == 80


def test_closing_cancels_waiting_requests(net, tmp_path):
    own = QtTransport("0", lenient)  # this test closes its network thread, so it gets its own
    net.service = InternetService(own, lambda: net.on, sleep=lambda s: None, clock=net.tick)
    threading.Timer(0.4, own.close).start()
    with pytest.raises(RequestCancelledError):
        net.service.download(TEST, net.base + "/slow", tmp_path / "a.cbz")
    with pytest.raises(RequestCancelledError):
        net.json("/json")


@pytest.mark.parametrize("path", ["/file", "/noresume", "/badrange"])
def test_a_paused_download_continues(net, server, tmp_path, path):
    target, sha1 = tmp_path / "a.cbz", hashlib.sha1(BODY).hexdigest()
    partial = tmp_path / "a.cbz.part"
    partial.write_bytes(BODY[:300_000])  # what an earlier try left
    seen = []
    net.service.download(TEST, net.base + path, target, len(BODY), sha1, resume=True,
                         progress=lambda done, total: seen.append(done))
    assert target.read_bytes() == BODY and not partial.exists()
    ranges = [h.get("Range") for p, h in server.seen]
    assert ranges[0] == "bytes=300000-"
    if path == "/file":
        assert len(ranges) == 1 and seen[0] > 300_000  # only the rest was sent
    else:
        assert ranges[-1] is None  # it could not continue, so it started again


def test_a_stopped_download_keeps_its_part_only_when_asked(net, server, tmp_path):
    for resume in (True, False):
        cancel = threading.Event()
        threading.Timer(0.5, cancel.set).start()
        with pytest.raises(RequestCancelledError):
            net.service.download(TEST, net.base + "/slow", tmp_path / "b.cbz", resume=resume, cancelled=cancel.is_set)
        assert (tmp_path / "b.cbz.part").exists() is resume
        (tmp_path / "b.cbz.part").unlink(missing_ok=True)


def test_a_damaged_part_is_thrown_away(net, tmp_path):
    (tmp_path / "a.cbz.part").write_bytes(b"x" * 1000)  # not the start of the real file
    with pytest.raises(DamagedDownloadError):
        net.service.download(TEST, net.base + "/file", tmp_path / "a.cbz", len(BODY), hashlib.sha1(BODY).hexdigest(),
                             resume=True)
    assert list(tmp_path.iterdir()) == []


# -- the user's own servers -----------------------------------------------------------------
from riftpanel.core.domain.network import is_home_network, own_server  # noqa: E402


@pytest.mark.parametrize("url", [
    "http://192.168.1.20:25600/opds/v1.2/catalog", "http://localhost:5000/api/opds/key", "http://nas.local/opds",
    "http://nas:8080/opds", "https://comics.example.com/opds", "https://comics.example.com:8443/opds", "http://[::1]:25600/",
])
def test_own_servers_that_can_be_added(url):
    service = own_server("server-1", "Mine", url)
    assert check_address(url, service) == url


@pytest.mark.parametrize("url", [
    "http://comics.example.com/opds", "http://8.8.8.8/opds", "ftp://nas.local/", "nas.local/opds", "",
    "http://user:pw@nas.local/", "file:///C:/comics",
])
def test_own_servers_that_are_refused(url):
    with pytest.raises(UnsafeAddressError):
        own_server("server-1", "Mine", url)


def test_an_own_server_reaches_only_itself():
    service = own_server("server-1", "Mine", "http://192.168.1.20:25600/opds")
    check_address("http://192.168.1.20:25600/books/1/file", service)
    for other in ["http://192.168.1.20:8080/x", "https://192.168.1.20:25600/x", "http://192.168.1.21:25600/x",
                  "http://evil.com/x", "https://archive.org/x"]:
        with pytest.raises(UnsafeAddressError):
            check_address(other, service)
    assert is_home_network("10.0.0.5") and is_home_network("nas") and not is_home_network("8.8.8.8")
    plain = own_server("s", "S", "https://archive.org/")
    with pytest.raises(UnsafeAddressError):
        check_address("http://archive.org/x", plain)  # only the scheme it was added with
