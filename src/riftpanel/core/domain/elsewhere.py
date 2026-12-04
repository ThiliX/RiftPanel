"""Legal places to find a comic: borrow it free from a library, read or buy it, or find a shop.

RiftPanel only builds the links. The user's browser opens them, so RiftPanel itself sends
nothing; the site that is opened sees the comic's title as the search."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import quote_plus

BORROW, READ, SHOP = "borrow", "read", "shop"
GROUPS = {BORROW: "Borrow it free from your library", READ: "Read or buy it", SHOP: "In a comic shop"}

_NOISE = re.compile(r"\([^)]*\)|\[[^\]]*\]|\{[^}]*\}")       # (2021) (Digital) [Scanner] {c2c}
_FILE_BITS = re.compile(r"\b(c2c|digital|webrip|hd|cbz|cbr|zip|rar)\b", re.IGNORECASE)
_ISSUE = re.compile(r"\s+#?0*(\d{1,4})$")                     # "Batman 005" -> "Batman", "5"
_MARVEL = re.compile(r"\bmarvel\b|\bavengers\b|\bx-men\b|spider-man|iron man|captain america|\bthor\b|\bhulk\b",
                     re.IGNORECASE)
_DC = re.compile(r"\bdc\b|batman|superman|wonder woman|justice league|\bflash\b|green lantern|aquaman|\bjoker\b",
                 re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class Place:
    name: str
    group: str  # BORROW, READ or SHOP
    note: str
    url: str


def search_words(title: str, series: str = "", issue: str = "") -> tuple[str, str]:
    """What to search for: the series (or a tidied title), and the issue number if known."""
    words = series.strip() or title.strip()
    words = _FILE_BITS.sub(" ", _NOISE.sub(" ", words.replace("_", " ")))
    words = " ".join(words.split()).strip(" -.,:")
    number = issue.strip().lstrip("#").lstrip("0") or ""
    found = _ISSUE.search(words)
    if found and not series.strip():
        number = number or found.group(1)
        words = words[: found.start()].strip(" -.,:")
    return words[:120], number[:8]


def places(title: str, series: str = "", issue: str = "", publisher: str = "") -> list[Place]:
    """Where to look. ``publisher``, when known, decides which publisher's own service is shown."""
    words, number = search_words(title, series, issue)
    if not words:
        return []
    asked = quote_plus(words)
    with_issue = quote_plus(f"{words} {number}".strip())
    found = [
        Place("Libby (OverDrive)", BORROW, "Free with a library card, on your phone or PC",
              f"https://www.overdrive.com/search?q={asked}"),
        Place("hoopla", BORROW, "Free with a library card, read straight away",
              f"https://www.hoopladigital.com/search?q={asked}"),
        Place("Kindle and ComiXology", READ, "Buy the digital issue or collection",
              f"https://www.amazon.com/s?k={with_issue}&i=digital-text"),
    ]
    text = f"{title} {series} {publisher}"
    if _MARVEL.search(text):
        found.append(Place("Marvel Unlimited", READ, "Marvel's own reading subscription", "https://www.marvel.com/unlimited"))
    if _DC.search(text):
        found.append(Place("DC Universe Infinite", READ, "DC's own reading subscription", "https://www.dcuniverseinfinite.com/"))
    found.append(Place("Comic Shop Locator", SHOP, "Find a comic shop near you", "https://www.comicshoplocator.com/"))
    return found


__all__ = ["BORROW", "GROUPS", "READ", "SHOP", "Place", "places", "search_words"]
