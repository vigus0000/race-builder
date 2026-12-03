"""Low reliability damages the car and risks retirement (OQ-11)."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from sim_helpers import (
    HEALTHY,
    MAX_COOLING,
    PROPERTY,
    STRESSED,
    car,
    lap,
    project_calibration,
    warning_codes,
)

DAMAGE_BELOW, RETIRE_BELOW = 0.7, 0.2


def effects(reliability):
    from app.sim.reliability import damage_effects

    return damage_effects(
        reliability,
        damage_below=DAMAGE_BELOW,
        retire_below=RETIRE_BELOW,
        min_power_factor=0.6,
        min_grip_factor=0.8,
    )


@pytest.mark.parametrize("reliability", [DAMAGE_BELOW, 0.9, 1.0])
def test_reliable_car_is_unharmed(reliability):
    result = effects(reliability)

    assert (result.power_factor, result.grip_factor) == (1.0, 1.0)
    assert result.retirement_risk == 0.0
    assert not result.retired


@PROPERTY
@given(reliability=st.floats(0.25, 0.65), drop=st.floats(0.01, 0.04))
def test_damage_grows_as_reliability_falls(reliability, drop):
    better, worse = effects(reliability), effects(reliability - drop)

    assert 0.6 <= worse.power_factor < better.power_factor < 1.0
    assert 0.8 <= worse.grip_factor < better.grip_factor < 1.0
    assert 0.0 < better.retirement_risk < worse.retirement_risk <= 1.0
    assert not worse.retired


@pytest.mark.parametrize("reliability", [0.19, 0.0])
def test_car_retires_below_the_retirement_threshold(reliability):
    result = effects(reliability)

    assert result.retired
    assert result.retirement_risk == 1.0
    assert (result.power_factor, result.grip_factor) == (0.6, 0.8)


def test_healthy_car_reports_no_damage():
    result = lap(car(HEALTHY))

    assert result.retirement_risk == 0.0
    assert not {"vehicle_damage", "retired", "reliability_low"} & warning_codes(result)


def test_stressed_engine_is_less_reliable():
    healthy, stressed = lap(car(HEALTHY)), lap(car(STRESSED))

    assert stressed.reliability_index < healthy.reliability_index
    assert stressed.retirement_risk > healthy.retirement_risk
    assert {"reliability_low", "vehicle_damage"} <= warning_codes(stressed)


def test_reliability_never_improves_with_more_rpm():
    values = [
        lap(car({"power_unit.max_rpm": rpm})).reliability_index
        for rpm in (12000.0, 16000.0, 19000.0, 22000.0)
    ]

    assert all(b <= a for a, b in zip(values, values[1:]))
    assert values[-1] < values[0]


def test_more_cylinders_are_kinder_at_high_rpm():
    def engine(cylinders):
        return car(
            {
                "power_unit.cylinders": cylinders,
                "power_unit.displacement_m3": 0.003,
                "power_unit.max_rpm": 18000.0,
                # Piston speed is under test, so keep heat out of the comparison.
                **MAX_COOLING,
            }
        )

    assert lap(engine(10)).reliability_index > lap(engine(6)).reliability_index


def thresholds(value):
    calibration = project_calibration()
    for key in ("reliability.damage_below", "reliability.retire_below"):
        calibration = calibration.with_value(key, value)
    return calibration


def test_damage_costs_speed_and_grip():
    from app.sim import CornerTest, LapTest

    from sim_helpers import stadium

    intact = lap(car(STRESSED), calibration=thresholds(0.0))
    damaged = lap(car(STRESSED))

    assert intact.retirement_risk == 0.0
    assert damaged.lap_time_s > intact.lap_time_s
    assert damaged.v_max_mps < intact.v_max_mps
    assert damaged.ay_max_g < intact.ay_max_g


def test_retirement_is_reported():
    result = lap(car(STRESSED), calibration=thresholds(1.0))

    assert result.retirement_risk == 1.0
    assert "retired" in warning_codes(result)
    retired = [w for w in result.warnings if w.code == "retired"]
    assert retired[0].severity == "critical"
