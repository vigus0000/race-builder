"""L2 building blocks: tyre, load transfer, aero, drivetrain, engine, thermal."""

import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from sim_helpers import G, PROPERTY

SHAPES = [(10.0, 1.3, 5000.0, 0.0), (12.0, 1.65, 4000.0, -0.5), (8.0, 1.9, 6000.0, 0.6)]


def magic_formula(slip, b, c, d, e):
    from app.sim.tire import magic_formula as implementation

    return implementation(slip, b, c, d, e)


@pytest.mark.parametrize("b, c, d, e", SHAPES)
@pytest.mark.parametrize("slip", [-0.3, -0.05, 0.0, 0.02, 0.1, 0.5])
def test_magic_formula_value(slip, b, c, d, e):
    x = b * slip
    expected = d * math.sin(c * math.atan(x - e * (x - math.atan(x))))

    assert magic_formula(slip, b, c, d, e) == pytest.approx(expected, abs=1e-9)


@pytest.mark.parametrize("b, c, d, e", SHAPES)
def test_magic_formula_peak_and_initial_slope(b, c, d, e):
    values = [magic_formula(i * 1e-3, b, c, d, e) for i in range(2000)]

    assert max(values) <= d * (1 + 1e-12)
    assert max(values) == pytest.approx(d, rel=1e-3)
    assert magic_formula(1e-6, b, c, d, e) / 1e-6 == pytest.approx(b * c * d, rel=1e-4)


def peak_force(fz, temp, **changes):
    from app.sim.tire import peak_friction_force_N

    values = {
        "mu_ref": 1.7,
        "load_sensitivity": 0.1,
        "fz_ref_N": 4000.0,
        "temp_opt_C": 100.0,
        "temp_width_C": 50.0,
    }
    return peak_friction_force_N(fz, temp, **{**values, **changes})


@PROPERTY
@given(fz=st.floats(500.0, 15000.0), extra=st.floats(100.0, 5000.0))
def test_more_load_gives_more_force_but_less_friction_coefficient(fz, extra):
    low, high = peak_force(fz, 100.0), peak_force(fz + extra, 100.0)

    assert high > low
    assert high / (fz + extra) < low / fz


@pytest.mark.parametrize("offset", [-40.0, 40.0])
def test_grip_is_best_at_the_optimum_temperature(offset):
    assert peak_force(4000.0, 100.0 + offset) < peak_force(4000.0, 100.0)


def test_peak_force_at_reference_conditions():
    assert peak_force(4000.0, 100.0) == pytest.approx(1.7 * 4000.0)
    assert peak_force(8000.0, 100.0, load_sensitivity=0.0) == pytest.approx(1.7 * 8000.0)


def axle_loads(mass, wheelbase, front_frac, cg_height, ax, df_front, df_rear):
    from app.sim.loads import axle_loads_N

    return axle_loads_N(mass, wheelbase, front_frac, cg_height, ax, df_front, df_rear)


@PROPERTY
@given(
    mass=st.floats(600.0, 1500.0),
    wheelbase=st.floats(2.5, 4.5),
    front_frac=st.floats(0.4, 0.6),
    cg_height=st.floats(0.2, 0.4),
    ax=st.floats(-30.0, 15.0),
    df_front=st.floats(0.0, 10000.0),
    df_rear=st.floats(0.0, 12000.0),
)
def test_axle_loads_add_up_to_weight_plus_downforce(
    mass, wheelbase, front_frac, cg_height, ax, df_front, df_rear
):
    front, rear = axle_loads(mass, wheelbase, front_frac, cg_height, ax, df_front, df_rear)

    assert front + rear == pytest.approx(mass * G + df_front + df_rear, rel=1e-12)


def test_static_loads_and_longitudinal_transfer():
    static = axle_loads(800.0, 3.6, 0.45, 0.3, 0.0, 1000.0, 1500.0)
    braking = axle_loads(800.0, 3.6, 0.45, 0.3, -20.0, 1000.0, 1500.0)
    transfer = 800.0 * 20.0 * 0.3 / 3.6

    assert static == pytest.approx((800 * G * 0.45 + 1000, 800 * G * 0.55 + 1500))
    assert braking == pytest.approx((static[0] + transfer, static[1] - transfer))


def test_aero_force_grows_with_speed_squared():
    from app.sim.aero import aero_force_N

    assert aero_force_N(1.2, 50.0, 3.0) == pytest.approx(0.5 * 1.2 * 2500 * 3.0)
    assert aero_force_N(1.2, 100.0, 3.0) == pytest.approx(4 * aero_force_N(1.2, 50.0, 3.0))


def test_engine_rpm_and_wheel_force():
    from app.sim.drivetrain import engine_rpm, wheel_force_N

    assert engine_rpm(50.0, 6.0, 0.33) == pytest.approx(50 / (2 * math.pi * 0.33) * 6 * 60)
    assert wheel_force_N(500.0, 6.0, 0.9, 0.33) == pytest.approx(500 * 6 * 0.9 / 0.33)


def piston_speed(displacement, cylinders, rpm):
    from app.sim.engine import mean_piston_speed_mps

    return mean_piston_speed_mps(displacement, cylinders, rpm, bore_stroke_ratio=1.0)


@pytest.mark.parametrize(
    "displacement, cylinders, rpm, expected",
    [
        (0.0016, 6, 15000.0, 34.9),
        (0.0016, 10, 15000.0, 29.4),
        (0.012, 6, 22000.0, 100.2),
    ],
)
def test_mean_piston_speed(displacement, cylinders, rpm, expected):
    assert piston_speed(displacement, cylinders, rpm) == pytest.approx(expected, abs=0.1)


def temperature_step(temp, dt, heat=200e3):
    from app.sim.thermal import temperature_step_C

    return temperature_step_C(
        temp, heat, conductance_WpK=4000.0, ambient_C=30.0, capacity_JpK=80e3, dt_s=dt
    )


def test_temperature_relaxes_exponentially_to_the_steady_state():
    steady = 30.0 + 200e3 / 4000.0
    expected = steady + (30.0 - steady) * math.exp(-10.0 * 4000.0 / 80e3)

    assert temperature_step(30.0, 10.0) == pytest.approx(expected)
    assert temperature_step(steady, 10.0) == pytest.approx(steady)
    assert temperature_step(30.0, 1e6) == pytest.approx(steady)


def test_temperature_step_does_not_depend_on_how_time_is_split():
    split = temperature_step(temperature_step(30.0, 3.0), 7.0)

    assert split == pytest.approx(temperature_step(30.0, 10.0))


def derate(temp):
    from app.sim.thermal import power_derate_factor

    return power_derate_factor(temp, limit_C=120.0, slope_per_K=0.02, floor=0.4)


def test_power_is_derated_above_the_temperature_limit():
    assert derate(20.0) == derate(120.0) == 1.0
    assert 1.0 > derate(125.0) > derate(135.0) >= 0.4
    assert derate(1000.0) == pytest.approx(0.4)
