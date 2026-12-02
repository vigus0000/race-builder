import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class PlayerRow:
    id: int
    name: str


def create(conn: sqlite3.Connection, name: str) -> PlayerRow:
    cursor = conn.execute("INSERT INTO players (name) VALUES (?)", (name,))
    return PlayerRow(id=cursor.lastrowid, name=name)


def get(conn: sqlite3.Connection, player_id: int) -> PlayerRow | None:
    row = conn.execute(
        "SELECT id, name FROM players WHERE id = ?", (player_id,)
    ).fetchone()
    return None if row is None else PlayerRow(*row)
