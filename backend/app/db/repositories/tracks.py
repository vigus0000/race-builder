"""Circuits. The reserved track __none__ has no data and is never listed."""

import sqlite3
from dataclasses import dataclass

from app.schemas.track import Track

RESERVED_SLUG = "__none__"


@dataclass(frozen=True)
class TrackRow:
    id: int
    track: Track


def _from_row(row: sqlite3.Row) -> TrackRow:
    return TrackRow(row["id"], Track.model_validate_json(row["data_json"]))


def upsert(conn: sqlite3.Connection, track: Track) -> None:
    conn.execute(
        "INSERT INTO tracks (slug, data_json) VALUES (?, ?) "
        "ON CONFLICT(slug) DO UPDATE SET data_json = excluded.data_json",
        (track.slug, track.model_dump_json()),
    )


def get(conn: sqlite3.Connection, slug: str) -> TrackRow | None:
    row = conn.execute(
        "SELECT id, data_json FROM tracks WHERE slug = ? AND data_json IS NOT NULL",
        (slug,),
    ).fetchone()
    return None if row is None else _from_row(row)


def list_all(conn: sqlite3.Connection) -> list[TrackRow]:
    rows = conn.execute(
        "SELECT id, data_json FROM tracks WHERE data_json IS NOT NULL ORDER BY id"
    )
    return [_from_row(row) for row in rows]


def reserved_id(conn: sqlite3.Connection) -> int:
    row = conn.execute(
        "SELECT id FROM tracks WHERE slug = ?", (RESERVED_SLUG,)
    ).fetchone()
    return row["id"]
