"""Calibration values. Every value needs a source."""

import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class CalibrationRow:
    id: int
    key: str
    value: float
    unit: str
    source: str


def create(
    conn: sqlite3.Connection, key: str, value: float, unit: str, source: str
) -> CalibrationRow:
    cursor = conn.execute(
        "INSERT INTO calibration (key, value, unit, source) VALUES (?, ?, ?, ?)",
        (key, value, unit, source),
    )
    return CalibrationRow(cursor.lastrowid, key, value, unit, source)


def upsert(
    conn: sqlite3.Connection, key: str, value: float, unit: str, source: str
) -> None:
    conn.execute(
        "INSERT INTO calibration (key, value, unit, source) VALUES (?, ?, ?, ?) "
        "ON CONFLICT(key) DO UPDATE SET "
        "value = excluded.value, unit = excluded.unit, source = excluded.source",
        (key, value, unit, source),
    )


def list_all(conn: sqlite3.Connection) -> list[CalibrationRow]:
    rows = conn.execute(
        "SELECT id, key, value, unit, source FROM calibration ORDER BY key"
    )
    return [CalibrationRow(*row) for row in rows]
