"""Halving the track segment length changes the lap time by less than 0.5%."""

import pytest

from sim_helpers import LEVELS, TRACKS, car, run


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("name", TRACKS)
@pytest.mark.parametrize("ds", [4.0, 2.0])
def test_lap_time_converges(level, name, ds):
    from app.sim import LapTest

    coarse = run(car(), LapTest(TRACKS[name](ds)), level).lap_time_s
    fine = run(car(), LapTest(TRACKS[name](ds / 2)), level).lap_time_s

    assert abs(fine - coarse) / coarse < 0.005
