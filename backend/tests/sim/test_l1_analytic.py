"""L1 point mass against closed form solutions."""

import math

import pytest

from sim_helpers import G


def vehicle(**changes):
    from app.sim.pointmass import PointMass

    values = {
        "mass_kg": 800.0,
        "mu": 1.5,
        "cl_a_m2": 0.0,
        "cd_a_m2": 0.0,
        "power_W": 600e3,
        "air_density_kgpm3": 1.225,
        "rolling_resistance": 0.0,
    }
    return PointMass(**{**values, **changes})


@pytest.mark.parametrize("speed", [20.0, 50.0, 83.333])
@pytest.mark.parametrize("mu", [0.8, 1.5, 2.2])
def test_braking_distance_without_aero(speed, mu):
    from app.sim.pointmass import simulate_straight

    run = simulate_straight(vehicle(mu=mu), speed, 0.0, ds_m=0.5)

    assert run.distance_m == pytest.approx(speed**2 / (2 * mu * G), rel=1e-3)
    assert run.duration_s == pytest.approx(speed / (mu * G), rel=1e-2)


@pytest.mark.parametrize("radius", [20.0, 100.0, 400.0])
@pytest.mark.parametrize("mu", [0.8, 1.8])
def test_corner_speed_without_downforce(radius, mu):
    from app.sim.pointmass import speed_profile

    n = 200
    ds = 2 * math.pi * radius / n
    speeds = speed_profile(
        vehicle(mu=mu, power_W=1e9), [1 / radius] * n, ds, closed=True
    )

    assert len(speeds) == n + 1
    for speed in speeds:
        assert speed == pytest.approx(math.sqrt(mu * G * radius), rel=1e-6)


@pytest.mark.parametrize("radius", [50.0, 100.0])
def test_corner_speed_with_downforce(radius):
    from app.sim.pointmass import speed_profile

    mass, mu, cl_a, rho = 800.0, 1.5, 2.0, 1.225
    n = 200
    ds = 2 * math.pi * radius / n
    car = vehicle(mass_kg=mass, mu=mu, cl_a_m2=cl_a, power_W=1e9)
    speeds = speed_profile(car, [1 / radius] * n, ds, closed=True)

    expected = math.sqrt(mu * mass * G * radius / (mass - mu * 0.5 * rho * cl_a * radius))
    assert speeds[0] == pytest.approx(expected, rel=1e-6)


@pytest.mark.parametrize(
    "power, cd_a, rho", [(300e3, 1.2, 1.225), (750e3, 1.3, 1.2), (750e3, 0.9, 1.0)]
)
def test_top_speed_is_set_by_the_power_balance(power, cd_a, rho):
    from app.sim.pointmass import simulate_straight

    car = vehicle(power_W=power, cd_a_m2=cd_a, air_density_kgpm3=rho)

    run = simulate_straight(car, 0.0, 150.0, ds_m=1.0)

    assert run.v_end_mps == pytest.approx((2 * power / (rho * cd_a)) ** (1 / 3), rel=5e-3)
