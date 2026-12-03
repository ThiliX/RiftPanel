"""Suggests comic details from a file or folder name. The user has the last word."""

from __future__ import annotations

import re

from .models import ComicDetails

_BRACKETS = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]")
_VOLUME = re.compile(r"\b(?:v|vol\.?|volume)\s*(\d{1,4})\b", re.IGNORECASE)
# "#7" is clearly an issue; a bare number only counts when zero-padded ("007").
_ISSUE = re.compile(r"#\s*(\d{1,4}(?:\.\d+)?)|(?<!\d)(0\d{1,3})(?!\d)")


def suggest_details(name: str) -> ComicDetails:
    title = re.sub(r"\s+", " ", name.replace("_", " ")).strip() or "Untitled comic"
    text = _BRACKETS.sub("", title)
    volume = issue = ""
    cut = len(text)
    if match := _VOLUME.search(text):
        volume = match.group(1).lstrip("0") or "0"
        cut = min(cut, match.start())
    rest = _VOLUME.sub(lambda m: " " * len(m.group()), text)
    if match := _ISSUE.search(rest):
        issue = (match.group(1) or match.group(2)).lstrip("0") or "0"
        if issue.startswith("."):
            issue = "0" + issue
        cut = min(cut, match.start())
    series = text[:cut].strip(" -#,.") if volume or issue else ""
    return ComicDetails(title=title, series=series, issue_number=issue, volume=volume)
