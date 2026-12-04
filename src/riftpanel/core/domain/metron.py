"""Reading Metron's answers. Anything unexpected is left out rather than trusted."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from .credits import Credits

ATTRIBUTION = "Comic data from Metron, licensed under CC BY-SA 4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"

# Metron's role names, lower case, to the names RiftPanel shows.
_ROLES = {
    "writer": "Writer", "script": "Writer", "story": "Writer", "plot": "Writer", "plotter": "Writer",
    "scripter": "Writer", "penciller": "Pencils", "breakdowns": "Pencils", "layouts": "Pencils",
    "inker": "Inks", "finishes": "Inks", "artist": "Art", "colorist": "Colors", "colors": "Colors",
    "colourist": "Colors", "letterer": "Letters", "cover": "Cover", "editor": "Editor",
    "editor in chief": "Editor", "group editor": "Editor", "senior editor": "Editor",
    "assistant editor": "Associate editor", "associate editor": "Associate editor",
    "translator": "Translator", "created by": "Created by",
}
_ORDER = ["Writer", "Pencils", "Inks", "Art", "Colors", "Letters", "Cover", "Editor", "Associate editor",
          "Translator", "Created by"]


@dataclass(frozen=True, slots=True)
class Candidate:
    """One issue in a search result."""

    id: int
    series: str
    volume: int
    year_began: int
    number: str
    cover_date: str

    @property
    def label(self) -> str:
        volume = f" vol. {self.volume}" if self.volume > 1 else ""
        return f"{self.series}{volume} ({self.year_began}) #{self.number}"


@dataclass(frozen=True, slots=True)
class IssueFacts:
    id: int
    series: str
    volume: int
    year_began: int
    number: str
    cover_date: str
    publisher: str
    description: str
    stories: tuple[str, ...]
    credits: Credits
    link: str

    @property
    def title(self) -> str:
        return f"{self.series} #{self.number}"


def _text(value: Any, limit: int = 200) -> str:
    return " ".join(str(value).split())[:limit] if isinstance(value, (str, int)) and not isinstance(value, bool) else ""


def _number(value: Any) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 10**9 else 0


def candidates(answer: Any) -> list[Candidate]:
    rows = answer.get("results") if isinstance(answer, Mapping) else None
    found = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, Mapping) or not isinstance(row.get("series"), Mapping):
            continue
        series = row["series"]
        candidate = Candidate(_number(row.get("id")), _text(series.get("name")), _number(series.get("volume")),
                              _number(series.get("year_began")), _text(row.get("number"), 20),
                              _text(row.get("cover_date"), 10))
        if candidate.id and candidate.series and candidate.number:
            found.append(candidate)
    return found


def credits_of(rows: Any) -> Credits:
    found: dict[str, list[str]] = {}
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, Mapping):
            continue
        name = _text(row.get("creator"), 80)
        roles = row.get("role") if isinstance(row.get("role"), list) else []
        for role in roles:
            label = _ROLES.get(_text(role.get("name") if isinstance(role, Mapping) else "", 40).lower())
            if name and label and name not in found.setdefault(label, []):
                found[label].append(name)
    return tuple((role, tuple(found[role])) for role in _ORDER if found.get(role))


def issue_facts(answer: Any) -> IssueFacts | None:
    if not isinstance(answer, Mapping) or not isinstance(answer.get("series"), Mapping):
        return None
    series = answer["series"]
    publisher = answer.get("publisher")
    link = _text(answer.get("resource_url"), 300)
    stories = answer.get("name") if isinstance(answer.get("name"), list) else []
    facts = IssueFacts(
        _number(answer.get("id")), _text(series.get("name")), _number(series.get("volume")),
        _number(series.get("year_began")), _text(answer.get("number"), 20), _text(answer.get("cover_date"), 10),
        _text(publisher.get("name")) if isinstance(publisher, Mapping) else "",
        " ".join(str(answer.get("desc") or "").split())[:4000] if isinstance(answer.get("desc"), str) else "",
        tuple(t for t in (_text(s) for s in stories[:20]) if t), credits_of(answer.get("credits")),
        link if link.startswith("https://metron.cloud/") else "",
    )
    return facts if facts.id and facts.series and facts.number else None


@dataclass(frozen=True, slots=True)
class Release:
    """A new issue from a big publisher. RiftPanel can't download these."""

    id: int
    series: str
    number: str
    name: str
    store_date: str
    image: str  # Metron's cover picture

    @property
    def title(self) -> str:
        return f"{self.series} #{self.number}"


def releases(answer: Any) -> list[Release]:
    rows = answer.get("results") if isinstance(answer, Mapping) else None
    found = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, Mapping) or not isinstance(row.get("series"), Mapping):
            continue
        image = _text(row.get("image"), 400)
        release = Release(_number(row.get("id")), _text(row["series"].get("name")), _text(row.get("number"), 20),
                          _text(row.get("issue")), _text(row.get("store_date") or row.get("cover_date"), 10),
                          image if image.startswith("https://") else "")
        if release.id and release.series and release.number:
            found.append(release)
    return found
