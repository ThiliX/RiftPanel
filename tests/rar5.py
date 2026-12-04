"""Writes small RAR5 files for tests: files are stored, not compressed.

Nothing here can create RAR files otherwise (WinRAR isn't free and bsdtar only reads
them), so the format's headers are written directly, following the RAR 5.0 notes."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

SIGNATURE = b"Rar!\x1a\x07\x01\x00"


def vint(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        out.append(byte | (0x80 if value else 0))
        if not value:
            return bytes(out)


def header(kind: int, flags: int, body: bytes, extra_area: bytes = b"", data_size: int | None = None) -> bytes:
    fields = vint(kind) + vint(flags)
    if extra_area:
        fields += vint(len(extra_area))
    if data_size is not None:
        fields += vint(data_size)
    fields += body + extra_area
    sized = vint(len(fields)) + fields
    return struct.pack("<I", zlib.crc32(sized)) + sized


def make_rar5(path: Path, files: list[tuple[str, bytes]]) -> Path:
    out = bytearray(SIGNATURE)
    out += header(1, 0, vint(0))  # main archive header, no flags
    for name, data in files:
        encoded = name.encode("utf-8")
        body = (
            vint(0x0004)                         # file flags: data CRC32 present
            + vint(len(data))                    # unpacked size
            + vint(0x20)                         # attributes: archive
            + struct.pack("<I", zlib.crc32(data))
            + vint(0)                            # compression: version 0, stored
            + vint(0)                            # host OS: Windows
            + vint(len(encoded)) + encoded
        )
        out += header(2, 0x0002, body, data_size=len(data)) + data   # 0x0002: a data area follows
    out += header(5, 0, vint(0))  # end of archive
    path.write_bytes(bytes(out))
    return path
