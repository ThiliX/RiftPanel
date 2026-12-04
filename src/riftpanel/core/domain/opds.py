"""Reading OPDS catalogs: the lists comic servers like Komga, Kavita and Calibre share.

Anything odd is left out rather than trusted. Links are made absolute here; the
internet layer still checks every one before it is used.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urljoin
from xml.etree import ElementTree

ATOM = "{http://www.w3.org/2005/Atom}"
DC = "{http://purl.org/dc/terms/}"
PSE = "{http://vaemendis.net/opds-pse/ns}"
OPENSEARCH = "{http://a9.com/-/spec/opensearch/1.1/}"
_ACQUIRE = "http://opds-spec.org/acquisition"
_IMAGE = ("http://opds-spec.org/image", "http://opds-spec.org/cover")
_THUMB = ("http://opds-spec.org/image/thumbnail", "http://opds-spec.org/thumbnail")
_STREAM = "http://vaemendis.net/opds-pse/stream"
# File types RiftPanel can open, and the ones it can't yet.
READABLE = {"application/zip": "cbz", "application/x-cbz": "cbz", "application/vnd.comicbook+zip": "cbz",
            "application/x-zip-compressed": "cbz"}
UNREADABLE = {"application/x-cbr": "CBR", "application/vnd.comicbook-rar": "CBR", "application/pdf": "PDF",
              "application/epub+zip": "EPUB", "application/x-cb7": "CB7", "application/x-mobipocket-ebook": "MOBI"}
MAX_ENTRIES = 1000


class FeedError(ValueError):
    """The server sent something that isn't an OPDS catalog."""


@dataclass(frozen=True, slots=True)
class Download:
    url: str
    kind: str  # "cbz", or the name of a format RiftPanel can't open yet
    size: int = 0

    @property
    def readable(self) -> bool:
        return self.kind == "cbz"


@dataclass(frozen=True, slots=True)
class Entry:
    id: str
    title: str
    author: str = ""
    summary: str = ""
    folder: str = ""  # a link to another list
    cover: str = ""
    download: Download | None = None
    pages: int = 0  # how many pages the server can stream one by one

    @property
    def is_book(self) -> bool:
        return self.download is not None


@dataclass(frozen=True, slots=True)
class Feed:
    title: str
    entries: tuple[Entry, ...] = ()
    next: str = ""  # more of the same list
    search: str = ""  # where to find the search form, or a search address with {searchTerms}
    up: str = ""
    extra: dict[str, str] = field(default_factory=dict)


def _xml(data: bytes) -> ElementTree.Element:
    # A catalog never needs a document type; refusing one stops entity tricks.
    if b"<!DOCTYPE" in data[:4096].upper() or b"<!ENTITY" in data.upper():
        raise FeedError("The server sent something RiftPanel won't read.")
    try:
        return ElementTree.fromstring(data)
    except (ElementTree.ParseError, ValueError, LookupError) as error:
        raise FeedError("The server sent something that isn't a comic catalog.") from error


def _text(element: ElementTree.Element | None, limit: int = 300) -> str:
    if element is None:
        return ""
    return " ".join("".join(element.itertext()).split())[:limit]


def _link(base: str, href: str | None) -> str:
    if not href or len(href) > 2000:
        return ""
    url = urljoin(base, href.strip())
    return url if url.startswith(("http://", "https://")) else ""


def _size(value: str | None) -> int:
    try:
        return max(0, int(value or 0))
    except ValueError:
        return 0


def parse_feed(data: bytes, base: str) -> Feed:
    root = _xml(data)
    if root.tag != f"{ATOM}feed":
        raise FeedError("The server sent something that isn't a comic catalog.")
    links = {}
    for link in root.findall(f"{ATOM}link"):
        rel = link.get("rel", "")
        if rel in ("next", "search", "up", "start") and rel not in links:
            links[rel] = _link(base, link.get("href"))
    entries = []
    for node in root.findall(f"{ATOM}entry")[:MAX_ENTRIES]:
        entry = _entry(node, base)
        if entry is not None:
            entries.append(entry)
    return Feed(_text(root.find(f"{ATOM}title"), 200) or "Catalog", tuple(entries), links.get("next", ""),
                links.get("search", ""), links.get("up", ""))


def _entry(node: ElementTree.Element, base: str) -> Entry | None:
    title = _text(node.find(f"{ATOM}title"), 300)
    if not title:
        return None
    folder = cover = thumb = ""
    download: Download | None = None
    pages = 0
    for link in node.findall(f"{ATOM}link"):
        rel, kind = link.get("rel", ""), link.get("type", "").split(";")[0].strip().lower()
        url = _link(base, link.get("href"))
        if not url:
            continue
        if rel.startswith(_ACQUIRE):
            found = Download(url, READABLE.get(kind) or UNREADABLE.get(kind) or (kind.split("/")[-1].upper() or "file"),
                             _size(link.get("length")))
            if download is None or (found.readable and not download.readable):
                download = found  # a readable copy wins
        elif rel in _THUMB:
            thumb = url
        elif rel in _IMAGE:
            cover = url
        elif rel == _STREAM:
            pages = _size(link.get(f"{PSE}count"))
        elif "atom+xml" in kind and not folder and rel in ("subsection", "", "alternate", "http://opds-spec.org/sort/new",
                                                           "http://opds-spec.org/featured", "collection"):
            folder = url
    if download is None and not folder:
        return None
    author = _text(node.find(f"{ATOM}author/{ATOM}name"), 120)
    summary = _text(node.find(f"{ATOM}summary"), 2000) or _text(node.find(f"{ATOM}content"), 2000)
    return Entry(_text(node.find(f"{ATOM}id"), 300) or title, title, author, summary,
                 "" if download else folder, thumb or cover, download, pages)


def search_template(data: bytes, base: str) -> str:
    """The search address from an OpenSearch description, with {searchTerms} in it."""
    root = _xml(data)
    for url in root.iter(f"{OPENSEARCH}Url"):
        if "atom" in url.get("type", "") and "{searchTerms}" in url.get("template", ""):
            template = url.get("template", "")
            absolute = _link(base, template.replace("{searchTerms}", "SEARCHTERMS"))
            return absolute.replace("SEARCHTERMS", "{searchTerms}") if absolute else ""
    return ""
