"""simulate() returns contract conforming results at both model levels."""

import re

import pytest
from pydantic import TypeAdapter

from sim_helpers import (
    G,
    LEVELS,
    all_tests,
    car,
    lap,
    length_m,
    project_calibration,
    run,
    stadium,
    warning_codes,
)

TEST_TYPES = ["wind", "straight", "corner", "lap"]


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("name", TEST_TYPES)
def test_result_follows_the_contract(level, name):
    from app.schemas import SimResult
    from app.schemas.hashing import spec_hash

    result = run(car(), all_tests()[name], level)
    data = result.model_dump(mode="json")

    TypeAdapter(SimResult).validate_python(data)
    assert result.test_type == name
    assert result.fidelity == "full"
    assert result.spec_hash == spec_hash(car())
    assert re.fullmatch(rf"sim-{level}-\d+\.\d+\.\d+\+cal\.[0-9a-f]{{8}}", result.model_version)


def test_model_version_follows_the_calibration():
    from app.sim import WindTest

    base = project_calibration()
    key = "environment.air_density_kgpm3"
    changed = base.with_value(key, base.value(key) * 1.1)

    before = run(car(), WindTest(), calibration=base)
    after = run(car(), WindTest(), calibration=changed)

    assert after.model_version != before.model_version
    assert after.summary.drag_ref_N > before.summary.drag_ref_N


@pytest.mark.parametrize("level", LEVELS)
def test_lap_is_a_flying_lap_over_the_whole_track(level):
    track = stadium()
    result = lap(car(), level)

    assert result.track_slug == track.slug
    assert result.samples.s_m[0] == 0
    assert result.samples.s_m[-1] == pytest.approx(length_m(track))
    assert result.samples.v_mps[-1] == pytest.approx(result.samples.v_mps[0], rel=0.01)
    assert len(result.sector_times_s) == len(track.sectors)
    assert result.v_max_mps == pytest.approx(max(result.samples.v_mps))
    assert result.v_min_mps == pytest.approx(min(result.samples.v_mps))
    assert 0.0 <= result.retirement_risk <= 1.0


def test_lap_temperatures_are_settled():
    samples = lap(car()).samples

    assert samples.engine_temp_C[-1] == pytest.approx(samples.engine_temp_C[0], abs=1.0)


def test_lap_needs_a_closed_track():
    from app.schemas import Track
    from app.sim import LapTest

    open_track = Track.model_validate({**stadium().model_dump(mode="json"), "closed": False})

    with pytest.raises(ValueError):
        run(car(), LapTest(open_track))


@pytest.mark.parametrize("level", LEVELS)
def test_straight_defaults(level):
    from app.sim import StraightTest

    accel = run(car(), StraightTest(), level)
    brake = run(car(), StraightTest(mode="brake"), level)

    assert accel.mode == "accel"
    assert accel.samples.v_mps[0] == pytest.approx(0.0, abs=1e-6)
    assert accel.v_end_mps == pytest.approx(83.333, abs=0.5)
    assert brake.samples.v_mps[0] == pytest.approx(83.333, abs=1e-6)
    assert brake.v_end_mps == pytest.approx(0.0, abs=0.5)
    assert brake.distance_m == pytest.approx(brake.samples.s_m[-1])
    assert set(brake.samples.throttle) == {0.0}


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("radius", [40.0, 150.0])
def test_corner_result_is_consistent(level, radius):
    from app.sim import CornerTest

    result = run(car(), CornerTest(radius_m=radius), level)
    gradient = result.understeer_gradient_deg_per_g
    expected = "neutral" if abs(gradient) < 0.05 else ("understeer" if gradient > 0 else "oversteer")

    assert result.radius_m == radius
    assert result.ay_max_g == pytest.approx(result.v_max_mps**2 / (radius * G), rel=0.02)
    assert result.balance == expected


@pytest.mark.parametrize("level", LEVELS)
def test_wind_sweep(level):
    from app.sim import WindTest

    result = run(car(), WindTest(), level)

    assert result.speed_mps == [20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0]
    for values in (result.downforce_N, result.drag_N):
        assert all(b > a > 0 for a, b in zip(values, values[1:]))
    for down, drag, ratio in zip(result.downforce_N, result.drag_N, result.lift_drag_ratio):
        assert ratio == pytest.approx(down / drag)
    assert all(0.0 <= b <= 1.0 for b in result.balance_front_frac)


def test_ride_height_changes_downforce():
    from app.sim import WindTest

    low = run(car(), WindTest())
    high = run(car({"aero.ride_height_front_m": 0.10}), WindTest())

    assert low.downforce_N != high.downforce_N


def test_overheating_derates_power():
    cold_limit = project_calibration().with_value("engine.temp_limit_C", 0.0)

    normal = lap(car())
    derated = lap(car(), calibration=cold_limit)

    assert {"engine_overtemp", "power_derate"} <= warning_codes(derated)
    assert derated.lap_time_s > normal.lap_time_s
