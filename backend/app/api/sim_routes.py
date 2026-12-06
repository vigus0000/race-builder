"""Simulation, estimate, track and run endpoints."""

import sqlite3
from time import perf_counter
from typing import Annotated

from fastapi import APIRouter, Header, Path
from pydantic import TypeAdapter, ValidationError

from app.api.deps import SQLITE_MAX_INT, Connection, current_player
from app.api.errors import ApiError, unbuildable
from app.db.repositories import car_versions, cars, runs, tracks
from app.schemas.car import CarSpec
from app.schemas.result import SimResult
from app.schemas.sim_api import (
    CarVersionRef,
    EstimateRequest,
    EstimateResult,
    RunRecord,
    SimRequest,
    SimResponse,
    TrackSummary,
)
from app.schemas.track import Track
from app.services import budget, simulation
from app.services import estimate as estimates

router = APIRouter(prefix="/api")

PlayerHeader = Annotated[str | None, Header()]


def _spec(
    car: CarSpec | CarVersionRef, conn: sqlite3.Connection, player_header: str | None
) -> CarSpec:
    """A referenced version is only readable by the player who owns the car."""
    if isinstance(car, CarSpec):
        return car
    player = current_player(conn, player_header)
    version = car_versions.get(conn, car.car_version_id)
    if version is None:
        raise ApiError("not_found", "找不到這個車輛版本")
    if cars.get(conn, version.car_id).player_id != player.id:
        raise ApiError("forbidden")
    return version.spec


def _require_testable(conn: sqlite3.Connection, **cars_by_field: CarSpec) -> None:
    """A car over budget cannot be tested; paths start with the field it came in."""
    problems = [
        (f"{field}.{path}", reason)
        for field, car in cars_by_field.items()
        for path, reason in budget.check(conn, car)
    ]
    if problems:
        raise unbuildable("超出預算或零件目錄的車不能測試", problems)


def _track(conn: sqlite3.Connection, slug: str) -> tracks.TrackRow:
    row = tracks.get(conn, slug)
    if row is None:
        raise ApiError("not_found", "找不到這條賽道")
    return row


@router.post("/simulate")
def simulate(
    body: SimRequest, conn: Connection, x_player_id: PlayerHeader = None
) -> SimResponse:
    started = perf_counter()
    car = _spec(body.car, conn, x_player_id)
    track = None if body.track_slug is None else _track(conn, body.track_slug)
    _require_testable(conn, car=car)
    run = simulation.run(
        conn,
        simulation.load_calibration(conn),
        car,
        body.test_type,
        body.fidelity,
        fuel_mode=body.fuel_mode,
        params=body.full_params(),
        track=track,
    )
    return SimResponse(
        run_id=run.run_id,
        cached=run.cached,
        elapsed_ms=(perf_counter() - started) * 1000,
        result=run.result,
    )


@router.post("/estimate")
def estimate(
    body: EstimateRequest, conn: Connection, x_player_id: PlayerHeader = None
) -> EstimateResult:
    base = None if body.base is None else _spec(body.base, conn, x_player_id)
    track = _track(conn, body.track_slug)
    # A referenced base is only something to compare with.
    given = {"base": body.base} if isinstance(body.base, CarSpec) else {}
    _require_testable(conn, car=body.car, **given)
    return estimates.estimate(conn, body.car, base, track)


@router.get("/tracks")
def list_tracks(conn: Connection) -> list[TrackSummary]:
    return [
        TrackSummary(
            slug=row.track.slug,
            name=row.track.name,
            source=row.track.source,
            downforce_class=row.track.downforce_class,
            closed=row.track.closed,
            length_m=row.track.length_m,
        )
        for row in tracks.list_all(conn)
    ]


@router.get("/tracks/{slug}")
def get_track(slug: str, conn: Connection) -> Track:
    return _track(conn, slug).track


@router.get("/runs/{run_id}")
def get_run(
    run_id: Annotated[int, Path(ge=1, le=SQLITE_MAX_INT)], conn: Connection
) -> RunRecord:
    row = runs.get(conn, run_id)
    if row is None:
        raise ApiError("not_found", "找不到這筆模擬結果")
    try:
        result = TypeAdapter(SimResult).validate_json(row.result_json)
    except ValidationError:
        # Stored under an older contract; the cache no longer answers with it.
        raise ApiError("not_found", "這筆模擬結果是舊版格式，請重新模擬") from None
    return RunRecord(run_id=row.id, result=result)
