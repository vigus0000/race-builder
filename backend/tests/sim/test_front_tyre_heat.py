"""Rolling deformation heats the tyres (docs/decisions/0007 section 5).

Heat from the axle force alone leaves a free rolling front tyre unheated on every
straight, so the front settled near 59 C whatever the warm-up.
"""

from functools import lru_cache

import pytest

from s3_helpers import SEEDS, track_file
from sim_helpers import car, project_calibration

LOAD_N = 5000.0
SPEED_MPS = 60.0


def vehicle():
    from app.sim.vehicle import Vehicle

    return Vehicle(car(), project_calibration(), "race")


def rolling_heat_W() -> float:
    coefficient = project_calibration().value("tire.rolling_resistance")
    return coefficient * LOAD_N * SPEED_MPS


def test_a_free_rolling_tyre_is_heated_by_its_load():
    heat = vehicle().tyre_heat_W(0.0, LOAD_N, SPEED_MPS)

    assert heat == pytest.approx(rolling_heat_W())


def test_heat_from_the_force_adds_to_the_heat_from_the_load():
    fraction = project_calibration().value("tire.heat_fraction")

    heat = vehicle().tyre_heat_W(3000.0, LOAD_N, SPEED_MPS)

    assert heat == pytest.approx(fraction * 3000.0 * SPEED_MPS + rolling_heat_W())


@lru_cache(maxsize=None)
def race_lap(slug: str):
    from app.schemas import Track
    from app.sim import LapTest, simulate

    test = LapTest(Track.model_validate(track_file(slug)))
    return simulate(car(), project_calibration(), test)


@pytest.mark.parametrize("slug", SEEDS)
def test_the_front_tyres_keep_their_temperature_over_a_timed_lap(slug):
    # Measured with the prototype: 80 to 88 C at the end, rear at most 113 C.
    samples = race_lap(slug).samples

    assert samples.tire_temp_front_C[-1] > 74.0
    assert max(samples.tire_temp_rear_C) < 125.0
