"""Finds who made a comic, from a ComicInfo.xml file or from text read off its pages."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from difflib import SequenceMatcher
from xml.etree import ElementTree

Credits = tuple[tuple[str, tuple[str, ...]], ...]  # (role, names), in the order shown

_ROLES: tuple[tuple[str, str], ...] = (
    ("", r"(?:(?:premium|open[- ]to[- ]order|incentive)\s+)*variant(?:\s+covers?)?"),  # too many to show
    ("Associate editor", r"(?:assoc(?:iate)?|asst|assistant|group|senior|managing)\.?\s+editors?"),
    ("Concept", r"concept\s+by(?:\s*/\s*story\s+consultant)?|story\s+consultant"),
    ("Writer", r"writers?|written\s+by|script(?:\s+by)?|story(?:\s+by)?|words(?:\s+by)?"),
    ("Pencils", r"pencils(?:\s+by)?|pencill?ers?"),
    ("Inks", r"inks(?:\s+by)?|inkers?"),
    ("Art", r"art(?:\s+by)?|artists?|illustrat(?:or|ed\s+by)|drawn\s+by"),
    ("Colors", r"colou?rs(?:\s+by)?|colou?rists?|colou?red\s+by"),
    ("Letters", r"letters(?:\s+by)?|letterers?|lettering|lettered\s+by"),
    ("Cover", r"(?:main\s+)?cover(?:\s+(?:art|artist|by))*"),
    ("Editor", r"editors?|edited\s+by"),
    ("Translator", r"translat(?:or|ion|ed\s+by)"),
    ("Created by", r"(?:[a-z-]+\s+){0,2}created\s+by"),
)
_ORDER = [role for role, _ in _ROLES if role]
_ORDER.sort(key=lambda role: ["Writer", "Concept", "Pencils", "Inks", "Art", "Colors", "Letters", "Cover",
                              "Editor", "Associate editor", "Translator", "Created by"].index(role))
_LABEL = re.compile(
    r"(?<![A-Za-z])(?:" + "|".join(f"(?P<r{i}>{pattern})" for i, (_, pattern) in enumerate(_ROLES))
    + r")(?:\s*[:;.]\s*|(?<=by)\s+)", re.IGNORECASE)
_WORD = r"(?:[A-ZÀ-ÖØ-Þ][\w.'’-]*|de|da|di|la|le|van|von)"
_NAME = re.compile(_WORD + r"(?: " + _WORD + r"){1,3}")
_SPLIT = re.compile(r"\s*(?:,|&|\+|•|/|\band\b|\bwith\b)\s*", re.IGNORECASE)
_XML_ROLES = (
    ("Writer", "Writer"), ("Penciller", "Pencils"), ("Inker", "Inks"), ("Colorist", "Colors"),
    ("Letterer", "Letters"), ("CoverArtist", "Cover"), ("Editor", "Editor"), ("Translator", "Translator"),
)


def tidy_name(name: str) -> str:
    """'CHRISTOS GAGE' -> 'Christos Gage', 'DeCASTRO' -> 'DeCastro'."""
    def word(w: str) -> str:
        if match := re.fullmatch(r"(De|Di|La|Le|Mc|Mac|Van)([A-Z]{2,})", w):
            return match[1] + match[2].capitalize()
        return re.sub(r"[^\W\d_]+", lambda m: m[0].capitalize(), w) if w.isupper() and len(w) > 1 else w
    return " ".join(word(w) for w in name.split())


def _names(text: str) -> list[str]:
    found = []
    for part in _SPLIT.split(text):
        part = " ".join(part.strip(" .:;-'\"").split())
        if _NAME.fullmatch(part) and len(part) >= 5:
            found.append(tidy_name(part))
    return found


def read_lines(lines: Iterable[str]) -> dict[str, list[str]]:
    """Roles and names on one page, or nothing if it isn't a credits page."""
    page: dict[str, list[str]] = {}
    for line in lines:
        marks = list(_LABEL.finditer(line))
        for mark, after in zip(marks, marks[1:] + [None]):
            role = next(_ROLES[i][0] for i in range(len(_ROLES)) if mark[f"r{i}"] is not None)
            names = _names(line[mark.end():after.start() if after else None])
            if role and names:
                page.setdefault(role, []).extend(names)
    return page if len(page) >= 2 else {}


def _same(a: str, b: str) -> bool:
    a, b = a.lower(), b.lower()
    first, other = a.split(), b.split()
    return SequenceMatcher(None, a, b).ratio() > 0.85 or (
        first[0] == other[0] and len(set(first) & set(other)) > 1)


def combine(pages: Sequence[dict[str, list[str]]]) -> Credits:
    """Names that most credits pages agree on, so a misread one loses."""
    result = []
    for role in _ORDER:
        votes: list[list] = []  # [spelling -> count]
        for page in pages:
            for name in dict.fromkeys(page.get(role, ())):
                for group in votes:
                    if any(_same(name, n) for n in group[0]):
                        group[0][name] = group[0].get(name, 0) + 1
                        break
                else:
                    votes.append([{name: 1}])
        if votes:
            top = max(sum(g[0].values()) for g in votes)
            names = [max(g[0], key=g[0].get) for g in votes if sum(g[0].values()) * 2 > top or top == 1]
            result.append((role, tuple(names)))
    return tuple(result)


def from_comic_info(data: bytes) -> Credits:
    """Credits in a ComicInfo.xml file. Anything odd about the file means none."""
    if len(data) > 1_000_000 or b"<!" in data.replace(b"<!--", b""):
        return ()
    try:
        root = ElementTree.fromstring(data)
    except (ElementTree.ParseError, ValueError, LookupError):
        return ()
    result = []
    for tag, role in _XML_ROLES:
        names = tuple(" ".join(n.split()) for n in (root.findtext(tag) or "").split(",") if n.strip())
        if names:
            result.append((role, names))
    return tuple(result)


def to_text(credits: Credits) -> str:
    return "\n".join(f"{role}: {', '.join(names)}" for role, names in credits)


def from_text(text: str) -> Credits:
    """What the user typed, one role on each line."""
    result = []
    for line in text.splitlines():
        role, mark, names = line.partition(":")
        people = tuple(" ".join(n.split()) for n in (names if mark else role).split(",") if n.strip())
        if people:
            result.append((role.strip() if mark and role.strip() else "By", people))
    return tuple(result)
