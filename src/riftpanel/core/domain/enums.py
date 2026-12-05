"""Enumerations shared by the whole core."""

from enum import Enum


class ReadingDirection(str, Enum):
    LEFT_TO_RIGHT = "ltr"
    RIGHT_TO_LEFT = "rtl"


class PageMode(str, Enum):
    SINGLE = "single"
    DOUBLE = "double"


class PageLayout(str, Enum):
    BOOK = "book"  # pages turned like a book
    WEBTOON = "webtoon"  # one long vertical scroll


class SourceType(str, Enum):
    FOLDER = "folder"
    ARCHIVE = "archive"
