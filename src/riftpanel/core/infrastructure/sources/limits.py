"""Safety limits for untrusted comic sources."""

from dataclasses import dataclass

IMAGE_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".webp"})
ZIP_EXTENSIONS = frozenset({".cbz", ".zip"})
RAR_EXTENSIONS = frozenset({".cbr", ".rar"})
ARCHIVE_EXTENSIONS = ZIP_EXTENSIONS | RAR_EXTENSIONS


@dataclass(frozen=True, slots=True)
class SourceLimits:
    max_entries: int = 10_000
    max_file_bytes: int = 128 * 1024 * 1024
    max_total_bytes: int = 4 * 1024 * 1024 * 1024
    max_info_bytes: int = 1_000_000
    max_compression_ratio: float = 200.0


def is_image_name(name: str) -> bool:
    dot = name.rfind(".")
    return dot > 0 and name[dot:].lower() in IMAGE_EXTENSIONS


def is_system_path(locator: str) -> bool:
    """Files created by operating systems rather than comic authors."""
    return any(part.startswith("._") or part == "__MACOSX" for part in locator.split("/"))
