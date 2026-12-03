"""Parts a player can choose (contract section 9.3)."""

import sqlite3
from collections.abc import Iterable
from dataclasses import astuple, dataclass


@dataclass(frozen=True)
class PartRow:
    key: str
    min_value: float | None
    max_value: float | None
    cost: float


def create(
    conn: sqlite3.Connection,
    key: str,
    cost: float,
    min_value: float | None = None,
    max_value: float | None = None,
) -> PartRow:
    conn.execute(
        "INSERT INTO parts_catalog (key, min_value, max_value, cost)"
        " VALUES (?, ?, ?, ?)",
        (key, min_value, max_value, cost),
    )
    return PartRow(key, min_value, max_value, cost)


def replace_all(conn: sqlite3.Connection, rows: Iterable[PartRow]) -> None:
    conn.execute("DELETE FROM parts_catalog")
    conn.executemany(
        "INSERT INTO parts_catalog (key, min_value, max_value, cost)"
        " VALUES (?, ?, ?, ?)",
        [astuple(row) for row in rows],
    )


def list_all(conn: sqlite3.Connection) -> list[PartRow]:
    rows = conn.execute(
        "SELECT key, min_value, max_value, cost FROM parts_catalog ORDER BY key"
    )
    return [PartRow(*row) for row in rows]
