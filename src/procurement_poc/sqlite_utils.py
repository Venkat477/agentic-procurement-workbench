"""SQLite connection lifecycle helpers for the local PoC stores."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


@contextmanager
def sqlite_connection(
    database: str | Path,
    *,
    timeout: float = 5.0,
) -> Iterator[sqlite3.Connection]:
    """Commit or roll back a short transaction, then always close its connection.

    ``sqlite3.Connection``'s built-in context manager handles transactions but
    deliberately leaves the connection open. Centralizing the lifecycle here
    avoids accumulating idle handles and locks across request threads.
    """
    connection = sqlite3.connect(database, timeout=timeout)
    try:
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()
