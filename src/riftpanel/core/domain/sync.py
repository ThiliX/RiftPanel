"""Reading progress shared with the user's own Komga and Kavita servers.

A comic downloaded from one of those servers remembers which book it was there. The link
never holds a key: Kavita's key stays in the Windows-locked store with the server's address."""

from __future__ import annotations

import re
from dataclasses import dataclass

KOMGA = "komga"
KAVITA = "kavita"

# Komga's OPDS catalogs hand out .../opds/v1.2/books/{id}/file/{name} (or /opds/v2/...).
_KOMGA = re.compile(r"^(https?://[^?#]+?)/opds/v(?:1\.2|2)/books/([A-Za-z0-9]{1,64})/file(?:/|$|\?)", re.I)
# Kavita's: .../api/opds/{key}/series/{s}/volume/{v}/chapter/{c}/download/{name}
_KAVITA = re.compile(
    r"^(https?://[^?#]+?)/api/opds/[^/?#]+/series/(\d{1,10})/volume/(\d{1,10})/chapter/(\d{1,10})/download(?:/|$|\?)", re.I
)
_KAVITA_KEY = re.compile(r"/api/opds/([^/?#]{1,200})(?:[/?#]|$)", re.I)


@dataclass(frozen=True, slots=True)
class ServerBook:
    server_id: str
    kind: str  # KOMGA or KAVITA
    book: str  # Komga's book id, or Kavita's "series/volume/chapter"
    base: str  # the server's own address, before its API: never a key

    @property
    def kavita_ids(self) -> tuple[int, int, int]:
        series, volume, chapter = (int(part) for part in self.book.split("/"))
        return series, volume, chapter


@dataclass(frozen=True, slots=True)
class Place:
    """Where the reader is: ``page`` counts from 0."""

    page: int
    done: bool


def server_book(server_id: str, url: str) -> ServerBook | None:
    """The server book behind a download address, when the server is Komga or Kavita."""
    if found := _KOMGA.match(url):
        return ServerBook(server_id, KOMGA, found.group(2), found.group(1).rstrip("/"))
    if found := _KAVITA.match(url):
        return ServerBook(server_id, KAVITA, "/".join(found.group(2, 3, 4)), found.group(1).rstrip("/"))
    return None


def kavita_key(catalog_url: str) -> str:
    found = _KAVITA_KEY.search(catalog_url)
    return found.group(1) if found else ""


def further(theirs: Place, ours: Place) -> bool:
    """Whether the server's place is further on than this computer's."""
    if theirs.done != ours.done:
        return theirs.done
    return theirs.page > ours.page


__all__ = ["KAVITA", "KOMGA", "Place", "ServerBook", "further", "kavita_key", "server_book"]
