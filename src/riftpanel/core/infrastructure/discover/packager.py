"""Turns downloaded pages into one CBZ file the library can open."""

from __future__ import annotations

import io
import os
import zipfile
from collections.abc import Callable, Iterable
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image

from ...domain.exceptions import RiftPanelError
from ...domain.network import DamagedDownloadError, RequestCancelledError

MAX_PAGES = 2000
MAX_MEMBER = 96 * 1024 * 1024
MAX_TOTAL = 3 * 1024 * 1024 * 1024
MAX_PIXELS = 120_000_000
# Only the formats scans and episodes come in: rarely used decoders are never reached.
FORMATS = ("JPEG", "JPEG2000", "PNG")


def comic_info(title: str, writer: str, year: int, notes: str, web: str, **more: str) -> bytes:
    if writer.casefold().startswith("unknown"):
        writer = ""
    fields = {"Title": title, "Writer": writer, "Penciller": writer, "Year": str(year) if year else "",
              "Notes": notes, "Web": web, **more}
    body = "".join(f"  <{k}>{escape(v)}</{k}>\n" for k, v in fields.items() if v)
    return ('<?xml version="1.0" encoding="utf-8"?>\n<ComicInfo>\n' + body + "</ComicInfo>\n").encode("utf-8")


def _jpeg(data: bytes) -> bytes:
    """A checked page as JPEG. Anything that isn't a sane picture is refused."""
    try:
        with Image.open(io.BytesIO(data), formats=FORMATS) as image:
            if image.width * image.height > MAX_PIXELS:
                raise DamagedDownloadError("A page in this download is far too large.")
            if image.format == "JPEG" and image.mode in ("RGB", "L"):
                image.verify()
                return data
            out = io.BytesIO()
            image.convert("RGB").save(out, "JPEG", quality=90, optimize=True)
            return out.getvalue()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        raise DamagedDownloadError("A page in this download is damaged.") from error


def write_cbz(
    target: Path,
    pages: Iterable[bytes],
    info: bytes,
    cancelled: Callable[[], bool] = lambda: False,
    progress: Callable[[int], None] = lambda done: None,
) -> Path:
    """Pages in reading order. The file appears under its name only when complete."""
    partial = target.with_name(target.name + ".part")
    try:
        count = 0
        with zipfile.ZipFile(partial, "w", zipfile.ZIP_STORED) as archive:
            archive.writestr("ComicInfo.xml", info)
            for count, page in enumerate(pages, start=1):
                if cancelled():
                    raise RequestCancelledError("Cancelled.")
                archive.writestr(f"page{count:04}.jpg", _jpeg(page))
                progress(count)
        if not count:
            raise DamagedDownloadError("This download has no pages.")
        os.replace(partial, target)
        return target
    except OSError as error:
        raise RiftPanelError("The comic could not be saved on this PC.") from error
    finally:
        partial.unlink(missing_ok=True)


def pages_in_zip(path: Path) -> tuple[int, Iterable[bytes]]:
    """Page pictures inside a scanned book's zip, in order, read safely."""
    try:
        archive = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as error:
        raise DamagedDownloadError("The download is not a readable zip file.") from error
    names, total = [], 0
    for info in archive.infolist():
        name = info.filename
        if info.is_dir() or not name.lower().endswith((".jp2", ".jpg", ".jpeg", ".png")):
            continue
        if name.startswith("/") or ".." in name.split("/") or "\\" in name or ":" in name or info.flag_bits & 1:
            archive.close()
            raise DamagedDownloadError("The download contains something unsafe.")
        total += info.file_size
        if info.file_size > MAX_MEMBER or total > MAX_TOTAL or len(names) >= MAX_PAGES:
            archive.close()
            raise DamagedDownloadError("The download is larger than a comic should be.")
        names.append(info)
    names.sort(key=lambda info: info.filename)

    def read() -> Iterable[bytes]:
        with archive:
            for info in names:
                with archive.open(info) as member:
                    data = member.read(MAX_MEMBER + 1)
                if len(data) > MAX_MEMBER:
                    raise DamagedDownloadError("A page in this download is far too large.")
                yield data

    return len(names), read()
