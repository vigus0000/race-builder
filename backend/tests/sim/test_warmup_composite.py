"""The timed lap follows one warm-up lap (docs/decisions/0005).

The composite circuit mixes slow, medium and fast corners with long straights.
"""

import json
from functools import lru_cache

import pytest

from contract_helpers import REPO_ROOT
from sim_helpers import car, lap, project_calibration, run

COMPOSITE = REPO_ROOT / "shared" / "fixtures" / "tracks" / "composite.json"
START = "tire.start_temp_C"


def composite():
    from app.schemas import Track

    return Track.model_validate(json.loads(COMPOSITE.read_text(encoding="utf-8")))


@lru_cache(maxsize=None)
def composite_lap():
    from app.sim import LapTest

    return run(car(), LapTest(composite(), fuel_mode="final_lap"))


def pieces(track) -> list[tuple[float, float]]:
    """(curvature, length) of each stretch of constant curvature."""
    result = []
    for kappa in track.curvature_1pm:
        if result and result[-1][0] == kappa:
            result[-1] = (kappa, result[-1][1] + track.ds_m)
        else:
            result.append((kappa, track.ds_m))
    return result


def halved(track):
    """The same circuit sampled twice as finely."""
    from app.schemas import Track

    data = track.model_dump(mode="json")
    for name in ("x_m", "y_m"):
        values = data[name]
        data[name] = [
            point
            for a, b in zip(values, values[1:] + values[:1])
            for point in (a, (a + b) / 2)
        ]
    for name in ("curvature_1pm", "grade", "bank_rad", "friction_scale"):
        data[name] = [value for value in data[name] for _ in range(2)]
    data["ds_m"] = track.ds_m / 2
    return Track.model_validate(data)


# The circuit


def test_composite_circuit_mixes_corners_and_straights():
    track = composite()
    corners = [(kappa, length) for kappa, length in pieces(track) if kappa]
    radii = [1 / abs(kappa) for kappa, _ in corners]

    assert track.closed
    assert track.source == "original"
    assert 3000 <= track.length_m <= 7000
    assert any(radius < 35 for radius in radii), "a slow corner"
    assert any(60 <= radius <= 120 for radius in radii), "a medium corner"
    assert any(radius > 180 for radius in radii), "a fast corner"
    assert any(k > 0 for k, _ in corners) and any(k < 0 for k, _ in corners)
    assert max(length for kappa, length in pieces(track) if not kappa) >= 600


def test_composite_lap_covers_slow_and_fast_running():
    result = composite_lap()

    assert result.v_min_mps < 25
    assert result.v_max_mps > 85
    assert len(set(result.samples.gear)) >= 5


def test_composite_lap_time_converges():
    from app.sim import LapTest

    fine = run(car(), LapTest(halved(composite()), fuel_mode="final_lap"))
    coarse = composite_lap()

    assert fine.lap_time_s == pytest.approx(coarse.lap_time_s, rel=0.005)


# The warm-up lap


def started_at(temp_C: float):
    return project_calibration().with_value(START, temp_C)


def test_the_warm_up_start_temperature_matters():
    warm = lap(car(), calibration=started_at(90.0))
    cooler = lap(car(), calibration=started_at(70.0))

    assert cooler.samples.tire_temp_front_C[0] < warm.samples.tire_temp_front_C[0]
    assert cooler.samples.tire_temp_rear_C[0] < warm.samples.tire_temp_rear_C[0]
    assert cooler.lap_time_s > warm.lap_time_s


def test_tyres_are_still_changing_but_the_engine_is_settled():
    samples = lap(car()).samples

    assert abs(samples.tire_temp_front_C[-1] - samples.tire_temp_front_C[0]) > 1.0
    assert samples.engine_temp_C[-1] == pytest.approx(samples.engine_temp_C[0], abs=1.0)


def test_exactly_one_warm_up_lap_comes_first():
    # Without tyre heat, and with grip that ignores temperature, both laps are
    # driven the same way, so the tyres cool by the same factor in each.
    calibration = (
        started_at(90.0)
        .with_value("tire.heat_fraction", 0.0)
        .with_value("tire.rolling_resistance", 0.0)
        .with_value("tire.temp_width_C", 1e9)
    )
    ambient = calibration.value("environment.ambient_temp_C")

    samples = lap(car(), calibration=calibration).samples

    for temps in (samples.tire_temp_front_C, samples.tire_temp_rear_C):
        start, end = temps[0] - ambient, temps[-1] - ambient
        assert 5.0 < start < 90.0 - ambient
        assert start / (90.0 - ambient) == pytest.approx(end / start, rel=1e-3)


def test_one_lap_does_not_fully_warm_cold_tyres():
    # A full length circuit: a short lap barely heats cold tyres at all.
    from app.sim import LapTest

    test = LapTest(composite(), fuel_mode="final_lap")
    samples = run(car(), test, calibration=started_at(25.0)).samples

    start, end = samples.tire_temp_rear_C[0], samples.tire_temp_rear_C[-1]
    assert start > 35.0
    assert end > start + 5.0
