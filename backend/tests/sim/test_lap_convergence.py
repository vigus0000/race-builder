"""The lap's thermal loop must settle (docs/decisions/0006 section 13).

On a straight, a step that starts just below the rev limit of a gear used to jump
into the next gear, which could not hold that speed. A tiny temperature change
then moved the whole speed profile, so the loop jumped between two laps.
"""

from functools import lru_cache

import pytest

from contract_helpers import load_fixture
from s3_helpers import track_file
from sim_helpers import project_calibration

REV_LIMIT_MPS = 50.0


class RevLimited:
    """Gains speed up to a rev limit; past it the next gear cannot hold it."""

    def __init__(self, corner_speed_mps: float = 20.0):
        self.corner_speed_mps = corner_speed_mps

    def limit_speed(self, condition):
        return self.corner_speed_mps if condition.curvature_1pm else 1000.0

    def accelerate(self, v, condition):
        return 5.0 if v < REV_LIMIT_MPS else -1.0

    def brake(self, v, condition):
        return 20.0


def straight_lap_speeds(ds_m: float) -> list[float]:
    """One slow corner segment followed by 1 km of straight."""
    from app.sim.model import Condition
    from app.sim.solver import closed_profile

    n = round(1000 / ds_m)
    conditions = [Condition(curvature_1pm=0.02)] + [Condition()] * n
    return closed_profile(RevLimited(), conditions, [ds_m] * len(conditions))


@pytest.mark.parametrize("ds_m", [4.0, 25.0])
def test_the_car_stays_on_the_limiter_instead_of_dropping_speed(ds_m):
    speeds = straight_lap_speeds(ds_m)
    top = speeds.index(max(speeds))

    # From the corner to the braking point the speed never falls.
    drops = [a - b for a, b in zip(speeds[1:top], speeds[2 : top + 1]) if b < a - 1e-3]
    assert drops == []
    assert max(speeds) == pytest.approx(REV_LIMIT_MPS, abs=0.01)


@lru_cache(maxsize=None)
def timed_lap(car_name: str, track_name: str, fidelity: str):
    from app.schemas import CarSpec, Track
    from app.sim.constants import FAST_CURVATURE_TOLERANCE_1PM, FAST_SEGMENT_M
    from app.sim.lap import run_lap
    from app.sim.path import coarse_path, full_path
    from app.sim.reliability import DamageEffects
    from app.sim.singletrack import SingleTrack
    from app.sim.vehicle import Vehicle

    spec = CarSpec.model_validate(load_fixture(f"cars/{car_name}.json"))
    track = Track.model_validate(track_file(track_name))
    vehicle = Vehicle(spec, project_calibration(), "race")
    if fidelity == "full":
        path = full_path(track)
    else:
        path = coarse_path(track, FAST_SEGMENT_M, FAST_CURVATURE_TOLERANCE_1PM)
    healthy = DamageEffects(1.0, 1.0, 0.0, False)
    return run_lap(vehicle, SingleTrack(vehicle), path, healthy)


def test_the_lap_that_used_to_oscillate_settles():
    lap = timed_lap("sample_high_downforce", "speedway", "full")

    # It ran all 80 iterations and stopped 0.28 K apart.
    assert lap.iterations <= 20
    assert lap.temperature_error_K < 0.05


@pytest.mark.parametrize("fidelity", ["full", "fast"])
@pytest.mark.parametrize("track", ["speedway", "composite", "twisty"])
def test_a_healthy_lap_reports_how_it_settled(track, fidelity):
    lap = timed_lap("example", track, fidelity)

    assert 1 <= lap.iterations <= 20
    assert 0 <= lap.temperature_error_K < 0.05


def test_the_changed_numbers_have_a_new_model_version():
    from app.sim import model_version

    assert model_version(project_calibration()).startswith("sim-L2-0.3.0+cal.")
