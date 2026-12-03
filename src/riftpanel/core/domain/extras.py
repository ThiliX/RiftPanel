"""Spots pages that are not part of the story: ads, interviews, scanner logos, repeats.

These are only suggestions. The user decides what is left out.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from .credits import read_lines
from .models import Page

LOGO, AD, REPEAT = "Scanner or logo page", "Ad or extra feature", "Repeated page"


@dataclass(frozen=True, slots=True)
class PageFacts:
    lines: tuple[str, ...] = ()  # text read on the page
    fingerprint: int = 0         # nearly equal for the same picture; 0 = too plain to compare


@dataclass(frozen=True, slots=True)
class Extra:
    locator: str
    reason: str


# Scanners name their logo so that it sorts last: zWater, zzz_group, ...
_LOGO_NAME = re.compile(r"^(?:(?:img|page|p)?[\W_]*\d+[\W_]+)?(?:z[A-Z]|zz+|_?tag\b|scan(?:ned|s|lated)?[\W_]*by)")
_MONTH = r"(?:january|february|march|april|may|june|july|august|september|october|november|december)"
_STRONG = [re.compile(p, re.IGNORECASE) for p in (
    r"\b(?:limited|ongoing) series\b", r"\b[\dIlB]{1,2}\W{0,2}[il]ssues?\b(?: series)?", r"\bspotlight on\b", r"\binterview with\b",
    r"\bon sale (?:now|in|this)\b", r"\bavailable (?:now|in|this|wherever)\b", r"\ball rights reserved\b",
    r"\bgraphic\W{1,3}novels?\b", r"\bcollect all\b", r"\bredeemable\b", r"\bvariant covers showcas",
    r"\bsubscri(?:be|ption)\b", r"\bpre-?order\b", r"\bbacklist\b", r"\banthology\b", r"\bindicia\b",
    r"\bissue #? ?\d+ launches\b", r"\bnew series\b", r"\bupcoming (?:stor|issue|title)", r"\bspecial edition\b",
    r"\bcomic shop\b", r"\b(?:18|19|20)\d\d ?[-–—] ?(?:19|20)\d\d\b", r"\blimited edition\b",
    r"\bblack (?:and|&|\S) white series\b", r"\bread the full interview\b",
)]
_WEAK = [re.compile(p, re.IGNORECASE) for p in (
    r"\bwritten\W{0,2}b[yg]\b(?!\s*:)", r"\bart b[yg]\b(?!\s*:)", r"\billustrated b[yg]\b", r"\bdon'?t miss\b",
    rf"\b{_MONTH} (?:\d{{1,2}},? )?20\d\d\b", r"#DC\w+", r"#1\b", r"\bcomics?\.com\b", r"\bwww\.", r"\bnext issue\b",
    r"\bfirst appearance\b", r"\baward-winn", r"\bheritage month\b", r"\bpublisher\b", r"\bin stores\b",
    r"\bdiscover\b", r"\bfeaturing\b", r"\bon sale\b", r"\bcelebrat(?:e|ing)\b",
    rf"^{_MONTH}$",
)]


def ad_score(lines: Sequence[str]) -> int:
    if len(read_lines(lines)) >= 3:
        return 0  # a credits page belongs to the story
    text = " ".join(lines)
    strong = sum(bool(p.search(text)) for p in _STRONG)
    weak = sum(any(p.search(line) for line in lines) for p in _WEAK)
    return strong * 2 + weak


_ENDING = re.compile(r"\bto be con(?:tinued|cluded)\b", re.IGNORECASE)
_BACK_NAME = re.compile(r"(?:^|[\W_])(?:back(?:[\W_]?cover)?|bc)(?:[\W_]|$)", re.IGNORECASE)
_BACK_TEXT = re.compile(r"\bISBN\b|\bUPC\b|(?:US ?\$?|\$) ?\d{1,2}[.,]\d\d\b")
_SAME_PICTURE = 10  # of 256 bits; different pages differ by 80 or more


def same_picture(a: int, b: int) -> bool:
    return bool(a and b) and (a ^ b).bit_count() <= _SAME_PICTURE


def _lowercase(lines: Sequence[str]) -> float:
    """Share of small letters. Most comics are lettered in capitals, articles are not."""
    text = "".join(lines)
    small, large = sum(c.islower() for c in text), sum(c.isupper() for c in text)
    return small / (small + large) if small + large >= 60 else 0.0


def find_back(pages: Sequence[Page], facts: Mapping[str, PageFacts]) -> str:
    """A page that really is the back cover, or nothing. The last image often isn't."""
    for page in reversed(pages[1:]):
        if _BACK_NAME.search(page.filename.rpartition(".")[0]):
            return page.locator
    last = facts.get(pages[-1].locator) if len(pages) > 1 else None
    return pages[-1].locator if last and _BACK_TEXT.search(" ".join(last.lines)) else ""


def _scores(group: Sequence[Page], text: Mapping[str, Sequence[str]]) -> list[int]:
    lines = [text.get(p.locator, ()) for p in group]
    small = [_lowercase(page) for page in lines]
    wordy = sorted(s for s, page in zip(small, lines) if len("".join(page)) >= 60)
    capitals = bool(wordy) and wordy[len(wordy) // 2] < 0.3
    scores, ended = [], False
    for at, page in enumerate(lines):
        score = words = ad_score(page)
        article = small[at] > 0.6 and len(read_lines(page)) < 3
        if capitals and article:
            score += 1
        if ended and (words or article):
            score += 2  # something wordy after "To be continued"
        ended = ended or (at > len(group) / 2 and any(_ENDING.search(line) for line in page))
        scores.append(score)
    return scores


def find_extras(pages: Sequence[Page], facts: Mapping[str, PageFacts]) -> list[Extra]:
    """``facts`` are by locator. Missing is fine."""
    text = {locator: f.lines for locator, f in facts.items()}
    folders: dict[str, list[Page]] = defaultdict(list)
    for page in pages:
        folders[page.locator.rpartition("/")[0]].append(page)
    found: dict[str, str] = {}
    seen: set[str] = set()
    for group in folders.values():
        sizes = Counter((p.width, p.height) for p in group)
        scores = _scores(group, text)
        for at, page in enumerate(group):
            lone = sizes[page.width, page.height] == 1
            usual = sizes.most_common(1)[0][0]
            if page.checksum and page.checksum in seen and at:
                found[page.locator] = REPEAT
            seen.add(page.checksum)
            if at == 0:
                continue  # the cover
            if _LOGO_NAME.match(page.filename):
                found[page.locator] = LOGO
            elif (at == len(group) - 1 and lone and len(group) > 4 and sizes[usual] > len(group) / 2
                  and abs(page.height - usual[1]) > usual[1] * 0.15 and not _spread(page, usual)
                  and len(" ".join(text.get(page.locator, ()))) < 40):
                found[page.locator] = LOGO
            elif scores[at] >= 3:
                found[page.locator] = AD
        # A page with a hint of advertising beside a clear ad is one too.
        for at, page in enumerate(group[1:], 1):
            beside = [p.locator for p in group[max(1, at - 1):at] + group[at + 1:at + 2]]
            if page.locator not in found and scores[at] >= 1 and any(found.get(b) for b in beside):
                found[page.locator] = AD
    _mark_repeated_pictures(folders, facts, found)
    # Never suggest leaving out most of a comic: the guess must be wrong.
    if len(found) * 2 > len(pages):
        return []
    return [Extra(p.locator, found[p.locator]) for p in pages if p.locator in found]


def _spread(page: Page, usual: tuple[int, int]) -> bool:
    """Two usual pages side by side."""
    return abs(page.width / page.height - 2 * usual[0] / usual[1]) < 0.1


def _mark_repeated_pictures(
    folders: Mapping[str, Sequence[Page]], facts: Mapping[str, PageFacts], found: dict[str, str]
) -> None:
    """A picture that ends several issues is a logo, whatever its file is called."""
    seen = [
        (page.locator, facts[page.locator].fingerprint, at == 0, at == len(group) - 1)
        for group in folders.values() for at, page in enumerate(group) if page.locator in facts
    ]
    for i, (locator, mine, first, last) in enumerate(seen):
        if first:
            continue
        twins = [j for j, other in enumerate(seen) if j != i and same_picture(mine, other[1])]
        if last and any(seen[j][3] for j in twins):
            found[locator] = LOGO
        elif twins and twins[0] < i:
            found.setdefault(locator, REPEAT)
