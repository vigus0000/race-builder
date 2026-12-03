"""Axle loads in simulation results. The tracks here are flat."""

import pytest

from sim_helpers import G, LEVELS, car, lap, run


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("radius", [60.0, 150.0, 300.0])
def test_steady_corner_loads_equal_weight_plus_downforce(level, radius):
    from app.sim import CornerTest, WindTest

    spec = car()
    result = run(spec, CornerTest(radius_m=radius), level)
    samples = result.samples
    steady = [i for i, ax in enumerate(samples.ax_g) if abs(ax) < 1e-3]

    assert len(steady) >= 2
    for i in (steady[0], steady[len(steady) // 2], steady[-1]):
        wind = run(spec, WindTest(speeds_mps=(samples.v_mps[i],)), level)
        expected = result.summary.total_mass_kg * G + wind.downforce_N[0]
        total = samples.fz_front_N[i] + samples.fz_rear_N[i]
        assert total == pytest.approx(expected, rel=1e-3)


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("test_type", ["lap", "accel", "brake"])
def test_loads_are_never_less_than_the_weight(level, test_type):
    from app.sim import StraightTest

    if test_type == "lap":
        result = lap(car(), level)
    else:
        result = run(car(), StraightTest(mode=test_type), level)
    weight = result.summary.total_mass_kg * G

    for front, rear in zip(result.samples.fz_front_N, result.samples.fz_rear_N):
        assert front >= 0 and rear >= 0
        assert front + rear >= weight * (1 - 1e-9)
