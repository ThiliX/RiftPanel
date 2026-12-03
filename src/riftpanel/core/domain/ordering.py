"""Deterministic natural page ordering.

``page2`` sorts before ``page10``. Files in a directory come before files in
its sub-directories, and a file called exactly "cover" or "front" opens its
directory.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable
from typing import Any

_NUMBER = re.compile(r"([0-9]+)")
_COVER_STEMS = {"cover", "front", "front cover", "frontcover", "front_cover", "fc"}


def _split_locator(locator: str) -> tuple[list[str], str]:
    *directories, filename = locator.split("/")
    return directories, filename


def _stem(filename: str) -> str:
    return filename.rsplit(".", 1)[0] if "." in filename else filename


def _tokens(text: str) -> tuple[tuple[int, Any], ...]:
    """Split text into comparable tokens; numbers sort before words."""
    return tuple(
        (0, int(part)) if _NUMBER.fullmatch(part) else (1, part.casefold())
        for part in _NUMBER.split(text)
        if part
    )


def natural_text_key(text: str) -> tuple[Any, ...]:
    """Natural sort key for names shown to people, such as titles."""
    return _tokens(" ".join(text.split()))


def natural_key(locator: str) -> tuple[Any, ...]:
    """Return a total-order sort key for a '/'-separated locator."""
    directories, filename = _split_locator(locator)
    stem = _stem(filename)
    key: list[Any] = [(2, _tokens(name)) for name in directories]
    rank = 0 if stem.casefold() in _COVER_STEMS else 1
    key.append((rank, _tokens(stem)))
    # The raw locator is a tie-breaker, so "p1" / "p01" never depend on input order.
    return (tuple(key), locator)


def sort_locators(locators: Iterable[str]) -> list[str]:
    return sorted(locators, key=natural_key)


def find_order_notes(locators: Iterable[str]) -> list[str]:
    """Explain anything that makes the automatic order worth double-checking."""
    ordered = sort_locators(locators)
    notes: list[str] = []

    equal: dict[Any, list[str]] = defaultdict(list)
    by_name: dict[str, set[str]] = defaultdict(set)
    unnumbered: list[str] = []
    numbered = 0
    for locator in ordered:
        directories, filename = _split_locator(locator)
        equal[natural_key(locator)[0]].append(filename)
        by_name[filename.casefold()].add("/".join(directories))
        if _NUMBER.search(_stem(filename)):
            numbered += 1
        elif _stem(filename).casefold() not in _COVER_STEMS:
            unnumbered.append(filename)

    for names in equal.values():
        if len(names) > 1:
            notes.append(f"These names share the same page number: {', '.join(names[:4])}.")
    repeated = sum(1 for folders in by_name.values() if len(folders) > 1)
    if repeated:
        notes.append(f"{repeated} file name(s) appear in more than one folder.")
    if unnumbered and numbered:
        notes.append(f"{len(unnumbered)} page(s) have no number, such as {unnumbered[0]}.")
    return notes
