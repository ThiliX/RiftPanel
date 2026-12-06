"""Progress sync with the user's own servers. Pretend Komga and Kavita servers answer over real connections."""

import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from PySide6.QtCore import QCoreApplication
from PySide6.QtGui import QGuiApplication

from riftpanel.core.application.services.internet_service import InternetService
from riftpanel.core.application.services.server_service import ServerService
from riftpanel.core.application.services.sync_service import SyncService
from riftpanel.core.domain.network import ServiceUnavailableError
from riftpanel.core.domain.sync import KAVITA, KOMGA, Place, server_book
from riftpanel.core.infrastructure.secrets.secret_store import SecretStore
from riftpanel.desktop.network.qt_transport import QtTransport

FEED = b'<feed xmlns="http://www.w3.org/2005/Atom"><title>Mine</title></feed>'
KEY = "k3y-0f-ann"
BASIC = "Basic " + base64.b64encode(b"ann:s3cret").decode()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _answer(self, status, body=b"", kind="application/json"):
        self.send_response(status)
        if body:
            self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        size = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(size) or b"null")

    def _seen(self, body=None):
        s = self.server
        s.seen.append((self.command, self.path, self.headers.get("Authorization"), body,
                       self.headers.get("Content-Type")))

    def do_GET(self):  # noqa: N802
        self._seen()
        s, path = self.server, self.path
        if path in ("/komga/opds/v1.2/catalog", f"/api/opds/{KEY}"):
            return self._answer(200, FEED, "application/atom+xml")
        if path.startswith("/komga/api/v1/books/0B1"):
            if self.headers.get("Authorization") != BASIC:
                return self._answer(401)
            return self._answer(200, json.dumps({"id": "0B1", "readProgress": s.komga_progress}).encode())
        if path == "/api/Series/12":
            if self.headers.get("Authorization") != f"Bearer {s.token}":
                return self._answer(401)
            return self._answer(200, json.dumps({"id": 12, "libraryId": 3}).encode())
        if path == "/api/Reader/get-progress?chapterId=56":
            if self.headers.get("Authorization") != f"Bearer {s.token}":
                return self._answer(401)
            return self._answer(200, json.dumps({"pageNum": s.kavita_page, "chapterId": 56}).encode())
        self._answer(404)

    def do_PATCH(self):  # noqa: N802
        body = self._body()
        self._seen(body)
        if self.path == "/komga/api/v1/books/0B1/read-progress" and self.headers.get("Authorization") == BASIC:
            return self._answer(204)
        self._answer(400)

    def do_POST(self):  # noqa: N802
        body = self._body()
        self._seen(body)
        s = self.server
        if self.path == f"/api/Plugin/authenticate?apiKey={KEY}&pluginName=RiftPanel":
            s.signins += 1
            s.token = f"tok{s.signins}"
            return self._answer(200, json.dumps({"username": "ann", "token": s.token}).encode())
        if self.path == "/api/Reader/progress":
            if self.headers.get("Authorization") != f"Bearer {s.token}" or s.expire:
                s.expire = False
                return self._answer(401)
            return self._answer(200)
        if self.path == "/moved":
            self.send_response(307)
            self.send_header("Location", "/elsewhere")
            self.end_headers()
            return
        self._answer(404)


@pytest.fixture(scope="module")
def qt():
    return QCoreApplication.instance() or QGuiApplication([])


@pytest.fixture(scope="module")
def transport(qt):
    shared = QtTransport("0")
    yield shared
    shared.close()


@pytest.fixture
def server():
    s = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    s.daemon_threads = True
    s.seen, s.signins, s.token, s.expire = [], 0, "", False
    s.komga_progress, s.kavita_page = None, 0
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s
    s.shutdown()


@pytest.fixture
def services(transport, tmp_path):
    internet = InternetService(transport, lambda: True)
    servers = ServerService(internet, SecretStore(tmp_path / "keys.json"), tmp_path / "servers.json")
    yield internet, servers, SyncService(servers, internet)
    internet.shutdown()


def at(server, path):
    return f"http://127.0.0.1:{server.server_port}{path}"


def test_download_addresses_name_the_server_book_without_any_key():
    komga = server_book("s1", "https://nas:25600/komga/opds/v1.2/books/0B1XYZ/file/Saga%201.cbz")
    assert komga is not None and (komga.kind, komga.book, komga.base) == (KOMGA, "0B1XYZ", "https://nas:25600/komga")
    assert server_book("s1", "https://nas/opds/v2/books/AB12/file").book == "AB12"
    kavita = server_book("s2", f"http://192.168.1.5:5000/api/opds/{KEY}/series/12/volume/34/chapter/56/download/x.cbz")
    assert (kavita.kind, kavita.book, kavita.base) == (KAVITA, "12/34/56", "http://192.168.1.5:5000")
    assert KEY not in repr(kavita)
    assert kavita.kavita_ids == (12, 34, 56)
    for other in ("https://calibre.local/get/cbz/12", "https://nas/opds/v1.2/books/../file", "ftp://nas/opds/v1.2/books/A/file"):
        assert server_book("s3", other) is None


def test_komga_hears_the_page_and_is_asked_where_the_reader_got_to(server, services):
    _, servers, sync = services
    s = servers.add("Komga", at(server, "/komga/opds/v1.2/catalog"), "ann", "s3cret")
    book = server_book(s.id, at(server, "/komga/opds/v1.2/books/0B1/file/Saga.cbz"))
    sync.send(book, Place(4, False), 20)
    sync.send(book, Place(19, True), 20)
    sent = [(m, p, a, b, t) for m, p, a, b, t in server.seen if m == "PATCH"]
    assert [b for *_, b, _ in sent] == [{"page": 5}, {"completed": True}]  # Komga counts pages from 1
    assert all(a == BASIC and t == "application/json" for _, _, a, _, t in sent)

    assert sync.fetch(book, 20) is None  # not started there
    server.komga_progress = {"page": 12, "completed": False}
    assert sync.fetch(book, 20) == Place(11, False)
    server.komga_progress = {"page": 20, "completed": True}
    assert sync.fetch(book, 20) == Place(19, True)


def test_kavita_signs_in_with_the_key_once_and_again_when_it_expires(server, services):
    _, servers, sync = services
    s = servers.add("Kavita", at(server, f"/api/opds/{KEY}"), "", "")
    book = server_book(s.id, at(server, f"/api/opds/{KEY}/series/12/volume/34/chapter/56/download/x.cbz"))
    sync.send(book, Place(7, False), 30)
    sync.send(book, Place(29, True), 30)
    progress = [b for m, p, _, b, _ in server.seen if p == "/api/Reader/progress"]
    assert progress == [
        {"volumeId": 34, "chapterId": 56, "pageNum": 7, "seriesId": 12, "libraryId": 3},
        {"volumeId": 34, "chapterId": 56, "pageNum": 30, "seriesId": 12, "libraryId": 3},  # finished: every page
    ]
    assert server.signins == 1 and [p for _, p, *_ in server.seen].count("/api/Series/12") == 1

    server.expire = True  # the sign-in ran out: one more sign-in, then it goes through
    sync.send(book, Place(8, False), 30)
    assert server.signins == 2

    server.kavita_page = 0
    assert sync.fetch(book, 30) is None
    server.kavita_page = 14
    assert sync.fetch(book, 30) == Place(14, False)
    server.kavita_page = 30
    assert sync.fetch(book, 30) == Place(29, True)
    # the key only ever went to Kavita's sign-in, on the server's own address
    assert all(KEY not in (a or "") for _, _, a, _, _ in server.seen)


def test_sent_data_is_never_redirected(server, services):
    internet, servers, _ = services
    s = servers.add("Kavita", at(server, f"/api/opds/{KEY}"), "", "")
    service, _, _ = servers.access(s.id)
    with pytest.raises(ServiceUnavailableError):
        internet.send(service, at(server, "/moved"), "POST", {"a": 1})
    assert not any(p == "/elsewhere" for _, p, *_ in server.seen)


def test_only_a_place_further_on_is_brought_over():
    from riftpanel.core.domain.sync import further, kavita_key

    assert further(Place(9, False), Place(3, False))
    assert not further(Place(3, False), Place(9, False))
    assert further(Place(0, True), Place(9, False))  # finished there
    assert not further(Place(40, False), Place(2, True))  # finished here stays finished
    assert kavita_key(f"https://nas/api/opds/{KEY}") == KEY
    assert kavita_key("https://nas/opds/v1.2/catalog") == ""
