"""Disk cache for small page previews, capped in size."""

from __future__ import annotations

import hashlib
import io
import logging
import os
import threading
from pathlib import Path

from PIL import Image

from ..imaging.processor import DecodedImage

log = logging.getLogger(__name__)


class ThumbnailDiskCache:
    def __init__(self, directory: Path, max_bytes: int = 200 * 1024 * 1024) -> None:
        self._directory = directory
        self._max_bytes = max_bytes

    def _path(self, key: str) -> Path:
        return self._directory / (hashlib.sha256(key.encode()).hexdigest() + ".jpg")

    def get(self, key: str) -> DecodedImage | None:
        path = self._path(key)
        try:
            with Image.open(io.BytesIO(path.read_bytes()), formats=("JPEG",)) as image:
                rgba = image.convert("RGBA")
            os.utime(path)
            return DecodedImage(rgba.width, rgba.height, rgba.tobytes())
        except (OSError, SyntaxError, ValueError):
            return None  # missing or damaged: the caller makes a new one

    def put(self, key: str, image: DecodedImage) -> None:
        path = self._path(key)
        temporary = path.with_suffix(f".{threading.get_ident()}.tmp")
        try:
            self._directory.mkdir(parents=True, exist_ok=True)
            pixels = Image.frombytes("RGBA", (image.width, image.height), image.rgba)
            paper = Image.new("RGB", pixels.size, "white")
            paper.paste(pixels, mask=pixels.getchannel("A"))
            paper.save(temporary, "JPEG", quality=85)
            temporary.replace(path)
        except OSError as error:
            log.warning("Thumbnail not cached: %s", error)

    def size(self) -> int:
        try:
            return sum(file.stat().st_size for file in self._directory.glob("*.jpg"))
        except OSError:
            return 0

    def clear(self) -> None:
        for file in self._directory.glob("*.jpg"):
            try:
                file.unlink(missing_ok=True)
            except OSError as error:
                log.warning("Preview not removed: %s", error)

    def cleanup(self) -> None:
        """Delete the least recently used previews until the cache fits its cap."""
        try:
            files = sorted(
                ((f.stat().st_mtime, f.stat().st_size, f) for f in self._directory.glob("*")),
                key=lambda item: item[0],
                reverse=True,
            )
        except OSError:
            return
        total = 0
        for _, size, file in files:
            total += size
            if total > self._max_bytes or file.suffix == ".tmp":
                try:
                    file.unlink(missing_ok=True)
                except OSError:
                    continue
