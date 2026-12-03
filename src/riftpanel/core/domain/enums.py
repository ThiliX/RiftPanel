"""Enumerations shared by the whole core."""

from enum import Enum


class ReadingDirection(str, Enum):
    LEFT_TO_RIGHT = "ltr"
    RIGHT_TO_LEFT = "rtl"


class PageMode(str, Enum):
    SINGLE = "single"
    DOUBLE = "double"


class SourceType(str, Enum):
    FOLDER = "folder"
    ARCHIVE = "archive"
