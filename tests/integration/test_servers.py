"""The user's own comic servers. A pretend OPDS server stands in for Komga or Kavita."""

import base64
import io
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from conftest import image_bytes
from PySide6.QtCore import QCoreApplication
from PySide6.QtGui import QGuiApplication

from riftpanel.core.application.services.download_sources import DownloadSources, locked_address, server_key
from riftpanel.core.application.services.internet_service import InternetService
from riftpanel.core.application.services.server_service import ServerService
from riftpanel.core.domain.exceptions import RiftPanelError
from riftpanel.core.domain.network import ServiceUnavailableError
from riftpanel.core.domain.opds import FeedError, parse_feed, search_template
from riftpanel.core.infrastructure.secrets.secret_store import SecretStore
from riftpanel.desktop.network.qt_transport import QtTransport

ATOM = 'xmlns="http://www.w3.org/2005/Atom" xmlns:pse="http://vaemendis.net/opds-pse/ns"'
NAV = "application/atom+xml;profile=opds-catalog;kind=navigation"


def comic():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        for n in range(1, 4):
            archive.writestr(f"page{n}.png", image_bytes(color=(n * 60, 20, 90)))
    return out.getvalue()


BOOK = comic()


def root_feed():
    return f"""<?xml version="1.0"?><feed {ATOM}><title>My Komga</title>
<link rel="search" type="application/opensearchdescription+xml" href="/opds/search.xml"/>
<entry><title>Spider Stories</title><id>s1</id><link rel="subsection" type="{NAV}" href="/opds/series/1"/></entry>
<entry><title>Empty entry</title><id>bad</id></entry>
</feed>""".encode()


def series_feed(page):
    nxt = '<link rel="next" type="application/atom+xml" href="/opds/series/1?page=2"/>' if page == 1 else ""
    first = f"""<entry><title>Spider Stories 1</title><id>b1</id><author><name>Ann Artist</name></author>
<summary>The first one.</summary>
<link rel="http://opds-spec.org/image/thumbnail" type="image/png" href="/covers/1.png"/>
<link rel="http://opds-spec.org/acquisition" type="application/x-cbz" href="/files/1.cbz" length="{len(BOOK)}"/>
<link rel="http://vaemendis.net/opds-pse/stream" type="image/jpeg" href="/pages/1/{{pageNumber}}" pse:count="3"/>
</entry>
<entry><title>Spider Stories Art Book</title><id>b2</id>
<link rel="http://opds-spec.org/acquisition" type="application/pdf" href="/files/2.pdf"/></entry>"""
    second = """<entry><title>Spider Stories 2</title><id>b3</id>
<link rel="http://opds-spec.org/acquisition" type="application/zip" href="/files/3.cbz"/></entry>"""
    return f"""<feed {ATOM}><title>Spider Stories</title>{nxt}{first if page == 1 else second}</feed>""".encode()


SEARCH = b"""<OpenSearchDescription xmlns="http://a9.com/-/spec/opensearch/1.1/">
<Url type="application/atom+xml;profile=opds-catalog" template="/opds/find?q={searchTerms}"/></OpenSearchDescription>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):  # noqa: N802
        self.server.seen.append((self.path, self.headers.get("Authorization")))
        wanted = "Basic " + base64.b64encode(b"ann:s3cret").decode()
        if self.headers.get("Authorization") != wanted:
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="komga"')
            self.end_headers()
            return
        path = self.path
        body, kind = {
            "/opds/catalog": (root_feed(), "application/atom+xml"),
            "/opds/series/1": (series_feed(1), "application/atom+xml"),
            "/opds/series/1?page=2": (series_feed(2), "application/atom+xml"),
            "/opds/search.xml": (SEARCH, "application/opensearchdescription+xml"),
            "/opds/find?q=spider%20one": (series_feed(2), "application/atom+xml"),
            "/covers/1.png": (image_bytes(), "image/png"),
            "/files/1.cbz": (BOOK, "application/zip"),
            "/notfeed": (b"<html>hello</html>", "text/html"),
            "/evil": (b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><feed/>', "application/atom+xml"),
        }.get(path, (None, ""))
        if body is None:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture(scope="module")
def qt():
    return QCoreApplication.instance() or QGuiApplication([])


@pytest.fixture(scope="module")
def transport(qt):
    shared = QtTransport("0")  # the real rules: a home-network address is allowed for own servers
    yield shared
    shared.close()


@pytest.fixture
def komga():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    server.seen = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()


@pytest.fixture
def service(transport, tmp_path):
    internet = InternetService(transport, lambda: True)
    yield ServerService(internet, SecretStore(tmp_path / "keys.json"), tmp_path / "servers.json")
    internet.shutdown()


def address(komga, path="/opds/catalog"):
    return f"http://127.0.0.1:{komga.server_port}{path}"


# -- reading catalogs ---------------------------------------------------------------------------
def test_reading_a_catalog():
    feed = parse_feed(series_feed(1), "http://nas:25600/opds/series/1")
    assert feed.title == "Spider Stories" and feed.next == "http://nas:25600/opds/series/1?page=2"
    first, art = feed.entries
    assert first.author == "Ann Artist" and first.pages == 3 and first.cover == "http://nas:25600/covers/1.png"
    assert first.download.readable and first.download.url == "http://nas:25600/files/1.cbz"
    assert art.download.kind == "PDF" and not art.download.readable
    folders = parse_feed(root_feed(), "http://nas/opds/catalog")
    assert [e.title for e in folders.entries] == ["Spider Stories"] and folders.entries[0].folder
    assert search_template(SEARCH, "http://nas/opds/search.xml") == "http://nas/opds/find?q={searchTerms}"


@pytest.mark.parametrize("data", [b"<html/>", b"not xml", b'<!DOCTYPE x [<!ENTITY a "a">]><feed/>',
                                  b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>x</title>'
                                  b'<link rel="subsection" type="application/atom+xml" href="javascript:alert(1)"/></entry></feed>'])
def test_odd_catalogs(data):
    try:
        feed = parse_feed(data, "http://nas/")
    except FeedError:
        return
    assert feed.entries == ()  # a link that isn't a web address is dropped


# -- a whole visit -----------------------------------------------------------------------------------
def test_add_browse_search_and_download(service, komga, tmp_path):
    with pytest.raises(ServiceUnavailableError, match="user name and password"):
        service.add("Mine", address(komga), "ann", "wrong")
    with pytest.raises(ServiceUnavailableError, match="didn't send a comic catalog"):
        service.add("Mine", address(komga, "/notfeed"), "ann", "s3cret")
    with pytest.raises(ServiceUnavailableError):
        service.add("Mine", address(komga, "/evil"), "ann", "s3cret")
    assert service.servers() == []
    added = service.add("Mine", address(komga), "ann", "s3cret")
    assert [s.name for s in service.servers()] == ["Mine"]
    assert "s3cret" not in (tmp_path / "keys.json").read_text() + (tmp_path / "servers.json").read_text()
    assert str(komga.server_port) not in (tmp_path / "servers.json").read_text()  # the address is locked away too

    root = service.open(added.id)
    series = service.open(added.id, root.entries[0].folder)
    more = service.open(added.id, series.next)
    assert [e.title for e in series.entries + more.entries] == ["Spider Stories 1", "Spider Stories Art Book", "Spider Stories 2"]
    found = service.search(added.id, "  spider   one ", root.search)
    assert [e.title for e in found.entries] == ["Spider Stories 2"]
    assert service.cover(added.id, series.entries[0].cover)[:4] == b"\x89PNG"

    book = series.entries[0]
    path = service.fetch(added.id, book.download.url, "Spider: Stories 1", book.download.size, lambda: False,
                         lambda share, what: None, tmp_path / "work", tmp_path / "comics")
    assert path.name == "Spider Stories 1.cbz" and path.read_bytes() == BOOK
    assert all(header for _, header in komga.seen[-4:])  # the password went with every request

    sources = DownloadSources(None, service)
    job = type("Job", (), {"key": server_key(added.id, book.download.url, book.download.size), "title": "Copy", "language": "",
                           "secret": locked_address(book.download.url)})
    again = sources.fetch_job(job, lambda: False, lambda share, what: None, tmp_path / "work2", tmp_path / "comics")
    assert again.read_bytes() == BOOK

    service.remove(added.id)
    assert service.servers() == []
    with pytest.raises(RiftPanelError):
        service.open(added.id)


def test_a_server_never_sends_the_password_elsewhere(service, komga):
    added = service.add("Mine", address(komga), "ann", "s3cret")
    with pytest.raises(RiftPanelError):
        service.open(added.id, "http://127.0.0.2:9/opds")  # another address: refused before anything is sent
    with pytest.raises(RiftPanelError):
        service.cover(added.id, "https://archive.org/x.png")
    assert all(path.startswith(("/opds", "/covers", "/files")) for path, _ in komga.seen)
