"""Run one test, answering from the runs table when it was already computed."""

import sqlite3
from typing import NamedTuple

from pydantic import TypeAdapter

from app.db.repositories import calibration as calibration_rows
from app.db.repositories import runs, tracks
from app.schemas.car import CarSpec
from app.schemas.hashing import scenario_hash, sim_hash, spec_hash
from app.schemas.result import SimResult
from app.schemas.sim_api import TestParams
from app.sim import (
    Calibration,
    CornerTest,
    LapTest,
    StraightTest,
    WindTest,
    model_version,
    simulate,
)

LEVEL = "L2"
_RESULT = TypeAdapter(SimResult)


class Run(NamedTuple):
    run_id: int
    cached: bool
    result: SimResult


def load_calibration(conn: sqlite3.Connection) -> Calibration:
    return Calibration.from_rows(calibration_rows.list_all(conn))


def _test(
    test_type: str,
    fuel_mode: str,
    params: TestParams | None,
    track: tracks.TrackRow | None,
):
    if test_type == "lap":
        return LapTest(track.track, fuel_mode=fuel_mode)
    if test_type == "wind":
        return WindTest(speeds_mps=tuple(params.speeds_mps), fuel_mode=fuel_mode)
    if test_type == "straight":
        return StraightTest(
            mode=params.mode,
            v_start_mps=params.v_start_mps,
            v_end_mps=params.v_end_mps,
            fuel_mode=fuel_mode,
        )
    return CornerTest(radius_m=params.radius_m, fuel_mode=fuel_mode)


def run(
    conn: sqlite3.Connection,
    calibration: Calibration,
    car: CarSpec,
    test_type: str,
    fidelity: str,
    fuel_mode: str = "race",
    params: TestParams | None = None,
    track: tracks.TrackRow | None = None,
) -> Run:
    """params must carry every default; a lap has a track and no params."""
    key = runs.RunKey(
        sim_hash=sim_hash(car),
        track_id=tracks.reserved_id(conn) if track is None else track.id,
        test_type=test_type,
        fidelity=fidelity,
        model_version=model_version(calibration, LEVEL),
        scenario_hash=scenario_hash(
            fuel_mode, params, None if track is None else track.track
        ),
    )
    stored = runs.find(conn, key)
    if stored is not None:
        result = _RESULT.validate_json(stored.result_json)
        # The stored car may have been painted differently (section 7.3).
        result = result.model_copy(update={"spec_hash": spec_hash(car)})
        return Run(stored.id, True, result)

    test = _test(test_type, fuel_mode, params, track)
    result = simulate(car, calibration, test, level=LEVEL, fidelity=fidelity)
    saved = runs.save(conn, key, result.model_dump_json())
    return Run(saved.id, False, result)
