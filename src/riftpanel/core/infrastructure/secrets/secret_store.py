"""Keeps the user's own service keys, locked by Windows to their account."""

from __future__ import annotations

import base64
import ctypes
import json
import logging
import os
import sys
import threading
from pathlib import Path

from ...domain.exceptions import RiftPanelError

log = logging.getLogger(__name__)
_SILENT = 0x1  # never show a window


class _Blob(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("data", ctypes.c_void_p)]


def _crypt(name: str, data: bytes) -> bytes:
    if sys.platform != "win32":
        raise RiftPanelError("Keys can only be saved on Windows.")
    function = getattr(ctypes.WinDLL("crypt32", use_last_error=True), name)
    function.argtypes = [ctypes.POINTER(_Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                         ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(_Blob)]
    function.restype = ctypes.c_int
    free = ctypes.WinDLL("kernel32").LocalFree
    free.argtypes, free.restype = [ctypes.c_void_p], ctypes.c_void_p
    buffer = ctypes.create_string_buffer(data, len(data))
    given, made = _Blob(len(data), ctypes.addressof(buffer)), _Blob()
    if not function(ctypes.byref(given), None, None, None, None, _SILENT, ctypes.byref(made)):
        raise RiftPanelError("Windows could not protect this key.")
    try:
        return ctypes.string_at(made.data, made.size)
    finally:
        free(made.data)


def protect(text: str) -> str:
    """Lock ``text`` to this Windows account; the result is safe to save in any file."""
    return base64.b64encode(_crypt("CryptProtectData", text.encode("utf-8"))).decode("ascii")


def unprotect(locked: str) -> str:
    """Undo ``protect``. Raises RiftPanelError if it can't be opened (another PC or account)."""
    try:
        return _crypt("CryptUnprotectData", base64.b64decode(locked, validate=True)).decode("utf-8")
    except (ValueError, UnicodeDecodeError) as error:
        raise RiftPanelError("This saved key could not be unlocked.") from error


class SecretStore:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()

    def _read(self) -> dict[str, str]:
        try:
            data = json.loads(self._path.read_text("utf-8"))
            return {str(k): str(v) for k, v in data.items()}
        except (OSError, ValueError, AttributeError):
            return {}

    def has(self, name: str) -> bool:
        with self._lock:
            return name in self._read()

    def get(self, name: str) -> str | None:
        with self._lock:
            locked = self._read().get(name)
        if locked is None:
            return None
        try:
            return unprotect(locked)
        except RiftPanelError:
            log.warning("A saved key could not be unlocked")  # e.g. copied from another PC
            return None

    def put(self, name: str, value: str) -> None:
        locked = protect(value)
        self._change(lambda data: data.__setitem__(name, locked))

    def remove(self, name: str) -> None:
        self._change(lambda data: data.pop(name, None))

    def _change(self, edit) -> None:
        with self._lock:
            data = self._read()
            edit(data)
            partial = self._path.with_suffix(".tmp")
            try:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                partial.write_text(json.dumps(data), "utf-8")
                os.replace(partial, self._path)
            except OSError as error:
                raise RiftPanelError("The key could not be saved.") from error
