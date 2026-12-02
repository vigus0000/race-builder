"""SQLite connections."""

import sqlite3
from pathlib import Path


def connect(db_path: Path | str) -> sqlite3.Connection:
    """Open a connection in autocommit mode with foreign keys enforced.

    Pass ":memory:" for a private in-memory database.
    """
    # A request may open and use its connection on different worker threads.
    conn = sqlite3.connect(db_path, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn
