"""Request dependencies: database connection, player and car ownership."""

import sqlite3
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Header, Path, Request

from app.api.errors import ApiError
from app.db.connection import connect
from app.db.repositories import cars, players

SQLITE_MAX_INT = 2**63 - 1


def get_connection(request: Request) -> Iterator[sqlite3.Connection]:
    conn = connect(request.app.state.db_path)
    try:
        yield conn
    finally:
        conn.close()


Connection = Annotated[sqlite3.Connection, Depends(get_connection)]


def current_player(
    conn: Connection,
    x_player_id: Annotated[str | None, Header()] = None,
) -> players.PlayerRow:
    if x_player_id is None:
        raise ApiError("bad_request", "缺少 X-Player-Id 標頭")
    if not (x_player_id.isascii() and x_player_id.isdigit()):
        raise ApiError("bad_request", "X-Player-Id 必須是玩家編號")
    number = int(x_player_id)
    player = players.get(conn, number) if number <= SQLITE_MAX_INT else None
    if player is None:
        raise ApiError("bad_request", "X-Player-Id 指向不存在的玩家")
    return player


CurrentPlayer = Annotated[players.PlayerRow, Depends(current_player)]


def owned_car(
    car_id: Annotated[int, Path(ge=1, le=SQLITE_MAX_INT)],
    player: CurrentPlayer,
    conn: Connection,
) -> cars.CarRow:
    car = cars.get(conn, car_id)
    if car is None:
        raise ApiError("not_found", "找不到這輛車")
    if car.player_id != player.id:
        raise ApiError("forbidden")
    return car


OwnedCar = Annotated[cars.CarRow, Depends(owned_car)]
