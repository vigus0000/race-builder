import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class CarRow:
    id: int
    player_id: int
    name: str


def create(conn: sqlite3.Connection, player_id: int, name: str) -> CarRow:
    cursor = conn.execute(
        "INSERT INTO cars (player_id, name) VALUES (?, ?)", (player_id, name)
    )
    return CarRow(id=cursor.lastrowid, player_id=player_id, name=name)


def get(conn: sqlite3.Connection, car_id: int) -> CarRow | None:
    row = conn.execute(
        "SELECT id, player_id, name FROM cars WHERE id = ?", (car_id,)
    ).fetchone()
    return None if row is None else CarRow(*row)


def list_by_player(conn: sqlite3.Connection, player_id: int) -> list[CarRow]:
    rows = conn.execute(
        "SELECT id, player_id, name FROM cars WHERE player_id = ? ORDER BY id",
        (player_id,),
    )
    return [CarRow(*row) for row in rows]
