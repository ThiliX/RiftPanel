"""Free comics RiftPanel can find, and why each one is allowed."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

PEPPER = "peppercarrot"
CLASSIC = "archive"


@dataclass(frozen=True, slots=True)
class Listing:
    key: str  # unique, safe in a picture address
    source: str  # PEPPER or CLASSIC
    title: str
    creator: str
    year: int
    rights: str  # why it may be shared, for people
    link: str  # the page this comes from, for the user's browser
    cover_url: str
    worldwide: bool = True  # free in most countries, not only the US
    languages: tuple[str, ...] = ()  # Pepper&Carrot translations
    extra: dict[str, str] = field(default_factory=dict, compare=False, hash=False)


@dataclass(frozen=True, slots=True)
class Classic:
    """A public domain comic on the Internet Archive, checked by hand."""

    identifier: str
    title: str
    creator: str
    year: int
    died: int  # 0 = not known
    country: str


# Each was looked at: really a comic, published before 1931, creator and date from the scan.
# Works published before 1931 are in the public domain in the United States.
CLASSICS: tuple[Classic, ...] = (
    Classic("DreamsOfTheRarebitFiend_201804", "Dreams of the Rarebit Fiend", "Winsor McCay", 1905, 1934, "US"),
    Classic("BusterBrownhisd00Outc", "Buster Brown, His Dog Tige and Their Troubles", "R. F. Outcault", 1904, 1928, "US"),
    Classic("myresolutionsbus00outc", "My Resolutions, Buster Brown", "R. F. Outcault", 1910, 1928, "US"),
    Classic("foxy-grandpa-flip-flaps", "Foxy Grandpa Flip Flaps", "Carl E. Schultze (Bunny)", 1905, 1939, "US"),
    Classic("foxy-grandpa-shows-the-boys-up-to-date-sports", "Foxy Grandpa Shows the Boys Up-to-Date Sports",
            "Carl E. Schultze (Bunny)", 1908, 1939, "US"),
    Classic("BringingUpFatherSeries1", "Bringing Up Father, Series 1", "George McManus", 1919, 1954, "US"),
    Classic("McGillLibrary-132334-5275", "Bringing Up Father", "George McManus", 1930, 1954, "US"),
    Classic("barneygooglehisf0000debe_d8b9", "Barney Google and His Faithful Nag Spark Plug", "Billy DeBeck", 1923, 1942, "US"),
    Classic("seamansiadventur00pear", "Seaman Si", "Perce Pearce", 1918, 0, "US"),
    Classic("unl_gassygus", "Gassy Gus: Safety First", "Unknown artist", 1925, 0, "US"),
    Classic("3876307", "Fipps, der Affe", "Wilhelm Busch", 1902, 1908, "Germany"),
    Classic("3876310", "Die Haarbeutel", "Wilhelm Busch", 1896, 1908, "Germany"),
)


def classic_rights(item: Classic, this_year: int) -> tuple[str, bool]:
    """Why it may be shared, and whether that holds in most countries too."""
    text = f"Published in {item.year}, so it is in the public domain in the United States."
    worldwide = bool(item.died) and this_year - item.died > 70
    if worldwide:
        text += f" {item.creator} died in {item.died}, so it is also free in countries that protect works for 70 years after the creator's death."
    else:
        text += " It may still be protected in some other countries."
    return text, worldwide


_SLUG = re.compile(r"^ep(\d{2,3})_([A-Za-z0-9-]+)$")


def episode_title(name: str) -> tuple[int, str] | None:
    """"ep01_Potion-of-Flight" -> (1, "Potion of Flight"). None for anything unexpected."""
    found = _SLUG.match(name)
    if not found:
        return None
    return int(found.group(1)), found.group(2).replace("-", " ")


def search(listings: list[Listing], query: str, source: str = "") -> list[Listing]:
    words = query.casefold().split()
    return [
        item for item in listings
        if (not source or item.source == source)
        and all(w in f"{item.title} {item.creator} {item.year}".casefold() for w in words)
    ]


# Names Windows keeps for devices, with or without an extension ("CON", "nul.cbz").
_RESERVED = frozenset({"CON", "PRN", "AUX", "NUL", *(f"COM{n}" for n in range(10)), *(f"LPT{n}" for n in range(10)),
                       "COM¹", "COM²", "COM³", "LPT¹", "LPT²", "LPT³"})


def safe_file_name(title: str) -> str:
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", title).strip(" .")
    name = (name or "Comic")[:120].rstrip(" .")
    if name.split(".")[0].strip().upper() in _RESERVED:
        name = f"{name}_"
    return name


# -- the wider Internet Archive search ------------------------------------------------
# Anyone can upload to the Internet Archive and type any date or licence, so a search
# result is only shown when every check below passes. Most importantly, the book must
# have been scanned by a library or museum, whose catalogue gives the publication date.
ARCHIVE_SUBJECTS = ("Comic books", "Comic strips", "Caricatures and cartoons", "Cartoons", "Picture stories",
                    "Bandes dessinées", "Bildergeschichten")
# Self-uploaded, lending-only or hidden collections: never trusted.
UNTRUSTED_COLLECTIONS = frozenset({
    "inlibrary", "printdisabled", "lendinglibrary", "comics_inbox", "comics", "folkscanomy", "magazine_rack",
    "magazine_packs", "opensource_media", "opensource", "community", "ourmedia", "deemphasize", "no-preview",
    "adultimages",
})
_IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,99}$")
_YEAR = re.compile(r"(?<!\d)(1[6-9]\d\d|20\d\d)(?!\d)")
_LIFE = re.compile(r"(?<!\d)(1[6-9]\d\d)\??\s*-\s*(1[6-9]\d\d|20\d\d)?(?!\d)")
_WORD = re.compile(r"[^\w'-]+")
# Books *about* cartoons rather than cartoons: catalogues, histories of art, bibliographies.
_REFERENCE = ("catalogue", "catalog", "exhibition", "bibliography", "dictionary", "index", "proceedings",
              "geschichte", "histoire", "historia")


def public_domain_until(this_year: int) -> int:
    """The last publication year that is public domain in the United States (95 years, from 1 January)."""
    return this_year - 96


def _many(value: object) -> list[str]:
    if isinstance(value, list):
        return [str(v) for v in value if isinstance(v, (str, int))]
    return [str(value)] if isinstance(value, (str, int)) and str(value) else []


def _one(value: object) -> str:
    found = _many(value)
    return found[0].strip() if found else ""


def archive_query(words: str, this_year: int) -> str:
    """An Internet Archive search that only asks for library scans old enough to be free."""
    terms = [w for w in _WORD.split(words.casefold()) if len(w.strip("'-")) > 1][:6]
    if not terms:
        return ""
    subjects = " OR ".join(f'"{s}"' for s in ARCHIVE_SUBJECTS)
    blocked = " OR ".join(sorted(UNTRUSTED_COLLECTIONS))
    asked = " AND ".join(f'(title:"{t}" OR creator:"{t}")' for t in terms)
    reference = " OR ".join(_REFERENCE)
    return (f"({asked}) AND subject:({subjects}) AND NOT title:({reference}) AND mediatype:texts"
            f" AND date:[1800-01-01 TO {public_domain_until(this_year)}-12-31]"
            f" AND scanningcenter:* AND NOT collection:({blocked})")


def person(creator: str) -> str:
    """"McCutcheon, John T. (John Tinney), 1870-1949, artist" -> "John T. McCutcheon"."""
    text = re.sub(r"\([^)]*\)", "", creator)
    parts = [p.strip() for p in text.split(",") if p.strip(" .") and not _YEAR.search(p)]
    parts = [p.rstrip(".") if len(p.rstrip(".").split()[-1]) > 1 else p for p in parts]  # keep "T." in "John T."
    roles = {"author", "artist", "illustrator", "editor", "cartoonist", "compiler", "joint author", "creator"}
    parts = [p for p in parts if p.casefold() not in roles]
    if len(parts) >= 2:
        return f"{parts[1]} {parts[0]}"[:80]
    return (parts[0] if parts else "Unknown")[:80]


def archive_listing(meta: dict, this_year: int) -> Listing | None:
    """A search result or item record turned into a listing, or None when any check fails."""
    identifier, title = _one(meta.get("identifier")), _one(meta.get("title"))
    if not _IDENTIFIER.match(identifier) or not title or _one(meta.get("mediatype")) != "texts":
        return None
    if any(word in _REFERENCE for word in _WORD.split(title.casefold())):
        return None  # not a comic
    # 1. Scanned by a library or museum, not uploaded by someone.
    collections = {c.casefold() for c in _many(meta.get("collection"))}
    if collections & UNTRUSTED_COLLECTIONS or not _one(meta.get("scanningcenter")):
        return None
    library = _one(meta.get("contributor")) or _one(meta.get("sponsor"))
    if not library:
        return None
    # 2. Not held back by the Internet Archive itself.
    if _one(meta.get("access-restricted-item")).casefold() == "true":
        return None
    if _one(meta.get("possible-copyright-status")) not in ("", "NOT_IN_COPYRIGHT"):
        return None
    # 3. Every date given is old enough, and the title doesn't name a later year.
    last = public_domain_until(this_year)
    years = [int(y) for field in ("date", "year") for v in _many(meta.get(field)) for y in _YEAR.findall(v)[:1]]
    if not years or max(years) > last or min(years) < 1800:
        return None
    if any(int(y) > last for y in _YEAR.findall(title)):
        return None
    year = max(years)
    # 4. The creator's life dates, when given, must fit, and say whether it's free elsewhere too.
    creator = _one(meta.get("creator"))
    life = _LIFE.search(creator)
    born, died = (int(life.group(1)), int(life.group(2) or 0)) if life else (0, 0)
    if born and born > year:
        return None
    name = person(creator) if creator else "Unknown"
    title = re.sub(r"\s*\[microform\]", "", " ".join(title.split())).strip(" :;,/.")[:160]
    rights = f"Published in {year}, so it is in the public domain in the United States. Scanned from the collection of {library[:80]}."
    worldwide = bool(died) and this_year - died > 70
    if worldwide:
        rights += f" {name} died in {died}, so it is also free in countries that protect works for 70 years after the creator's death."
    else:
        rights += " It may still be protected in some other countries."
    return Listing(
        f"ia-{identifier}", CLASSIC, title, name, year, rights, f"https://archive.org/details/{identifier}",
        f"https://archive.org/services/img/{identifier}", worldwide,
        extra={"identifier": identifier, "found": "search"},
    )
