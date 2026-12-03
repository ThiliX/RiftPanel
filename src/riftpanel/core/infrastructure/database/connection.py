"""Opens the database, upgrades its schema, and wraps errors."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

from ...domain.exceptions import LibraryError
from .schema import MIGRATIONS

log = logging.getLogger(__name__)


class Database:
    """One connection, used from the thread that created it. Path None = memory only."""

    def __init__(self, path: Path | None, migrations: Sequence[str] = MIGRATIONS) -> None:
        self._path = path
        try:
            if path is not None:
                path.parent.mkdir(parents=True, exist_ok=True)
            self._connection = sqlite3.connect(path or ":memory:", timeout=5, isolation_level=None)
        except (sqlite3.Error, OSError) as error:
            raise LibraryError("Your library file could not be opened.") from error
        try:
            self._connection.row_factory = sqlite3.Row
            self._connection.execute("PRAGMA foreign_keys = ON")
            self._migrate(migrations)
            if path is not None:
                self._connection.execute("PRAGMA journal_mode = WAL")
                self._connection.execute("PRAGMA synchronous = NORMAL")
        except (sqlite3.Error, OSError) as error:
            self._connection.close()
            raise LibraryError("Your library file is damaged or cannot be used.") from error
        except LibraryError:
            self._connection.close()
            raise

    @property
    def version(self) -> int:
        return self._connection.execute("PRAGMA user_version").fetchone()[0]

    def _migrate(self, migrations: Sequence[str]) -> None:
        version = self.version
        if version > len(migrations):
            raise LibraryError("Your library was made by a newer version of RiftPanel.")
        if 0 < version < len(migrations) and self._path is not None:
            self._back_up(version)
        for number in range(version, len(migrations)):
            log.info("Upgrading library to version %d", number + 1)
            # One transaction per step, so an upgrade is never left half done.
            try:
                self._connection.executescript(
                    f"BEGIN IMMEDIATE; {migrations[number]}; PRAGMA user_version = {number + 1}; COMMIT;"
                )
            except sqlite3.Error:
                if self._connection.in_transaction:
                    self._connection.execute("ROLLBACK")
                raise

    def _back_up(self, version: int) -> None:
        target = sqlite3.connect(self._path.with_suffix(f".v{version}.bak"))
        try:
            self._connection.backup(target)
        finally:
            target.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Commit everything or nothing. Not re-entrant."""
        try:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield self._connection
                self._connection.execute("COMMIT")
            except BaseException:
                if self._connection.in_transaction:
                    self._connection.execute("ROLLBACK")
                raise
        except sqlite3.Error as error:
            log.exception("Database write failed")
            raise LibraryError("Your library could not be saved.") from error

    def query(self, sql: str, parameters: Sequence[object] = ()) -> list[sqlite3.Row]:
        try:
            return self._connection.execute(sql, parameters).fetchall()
        except sqlite3.Error as error:
            log.exception("Database read failed")
            raise LibraryError("Your library could not be read.") from error

    def close(self) -> None:
        self._connection.close()
