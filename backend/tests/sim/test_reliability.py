"""Reliability, damage and retirement (docs/decisions/0010).

Every part counts on its own: the further past its threshold, the faster the
chance of failing grows. Only past the limit is the car damaged on the lap.
"""

import math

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

SHARPNESS, FAILURE_AT_LIMIT = 4.0, 0.5
DAMAGE_SPAN, MIN_POWER = 0.5, 0.6


def hazard(excess):
    from app.sim.reliability import hazard

    return hazard(excess, sharpness=SHARPNESS, failure_at_limit=FAILURE_AT_LIMIT)


def effects(peak_excess):
    from app.sim.reliability import lap_damage

    return lap_damage(peak_excess, damage_span=DAMAGE_SPAN, min_power_factor=MIN_POWER)


@pytest.mark.parametrize("excess", [-3.0, -0.1, 0.0])
def test_there_is_no_hazard_up_to_the_threshold(excess):
    assert hazard(excess) == 0.0


@pytest.mark.parametrize(
    "excess, failure",
    [
        (0.1, 0.0063),
        (0.25, 0.022),
        (0.5, 0.079),
        (0.75, 0.219),
        (1.0, 0.5),
        (1.25, 0.851),
        (1.5, 0.9945),
    ],
)
def test_the_chance_of_failing_when_held_at_an_excess(excess, failure):
    assert 1 - math.exp(-hazard(excess)) == pytest.approx(failure, abs=5e-4)


@PROPERTY
@given(excess=st.floats(0.2, 3.0), step=st.floats(0.01, 0.1))
def test_the_hazard_grows_ever_faster(excess, step):
    before = hazard(excess) - hazard(excess - step)
    after = hazard(excess + step) - hazard(excess)

    assert 0 < before < after


def test_the_hazard_stays_finite():
    assert hazard(1000.0) == hazard(5.0)
    assert math.isfinite(hazard(1000.0))


def test_time_past_the_threshold_counts_by_its_length():
    from app.sim.reliability import mean_hazard

    # 9 s below the threshold of 130, 1 s at the limit of 150.
    value = mean_hazard(
        [120.0, 150.0],
        [9.0, 1.0],
        threshold=130.0,
        limit=150.0,
        sharpness=SHARPNESS,
        failure_at_limit=FAILURE_AT_LIMIT,
    )

    assert value == pytest.approx(hazard(1.0) / 10)


def test_the_excess_runs_from_the_threshold_to_the_limit():
    from app.sim.reliability import excess

    assert excess(130.0, 130.0, 150.0) == 0.0
    assert excess(140.0, 130.0, 150.0) == 0.5
    assert excess(150.0, 130.0, 150.0) == 1.0
    assert excess(120.0, 130.0, 150.0) == -0.5


@pytest.mark.parametrize("peak", [-2.0, 0.0, 0.99, 1.0])
def test_a_car_within_its_limits_is_unharmed(peak):
    result = effects(peak)

    assert result.power_factor == 1.0
    assert result.retirement_risk == 0.0
    assert not result.retired


@PROPERTY
@given(peak=st.floats(1.05, 1.4), rise=st.floats(0.01, 0.05))
def test_damage_grows_past_the_limit(peak, rise):
    lesser, greater = effects(peak), effects(peak + rise)

    assert MIN_POWER < greater.power_factor < lesser.power_factor < 1.0
    assert 0.0 < lesser.retirement_risk < greater.retirement_risk < 1.0
    assert not greater.retired


@pytest.mark.parametrize("peak", [1.5, 3.0, 100.0])
def test_the_car_retires_far_past_the_limit(peak):
    result = effects(peak)

    assert result.retired
    assert result.retirement_risk == 1.0
    assert result.power_factor == MIN_POWER


def test_healthy_car_reports_no_damage():
    result = lap(car(HEALTHY))

    assert result.retirement_risk == 0.0
    assert result.reliability_index == 1.0
    assert result.reliability_parts.engine_thermal == 1.0
    assert result.reliability_parts.engine_mechanical == 1.0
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


def calibrated(**values):
    """The project calibration with some engine reliability values replaced."""
    calibration = project_calibration()
    for name, value in values.items():
        calibration = calibration.with_value(f"reliability.{name}", value)
    return calibration


NEVER_MECHANICAL = {
    "piston_speed_threshold_mps": 1000.0,
    "piston_speed_limit_mps": 2000.0,
}
NEVER = {
    "engine_temp_threshold_C": 100000.0,
    "engine_temp_limit_C": 200000.0,
    **NEVER_MECHANICAL,
}


def thermal(threshold, limit):
    """Only the engine temperature wears, between the two given values."""
    return calibrated(
        engine_temp_threshold_C=threshold,
        engine_temp_limit_C=limit,
        **NEVER_MECHANICAL,
    )


def untouched():
    return lap(car(HEALTHY), calibration=calibrated(**NEVER))


def test_wear_short_of_the_limit_does_not_slow_the_lap():
    peak = untouched().engine_temp_max_C

    worn = lap(car(HEALTHY), calibration=thermal(peak - 5, peak + 5))

    assert 0.0 < worn.reliability_index < 1.0
    assert worn.retirement_risk == 0.0
    assert worn.lap_time_s == untouched().lap_time_s
    assert "vehicle_damage" not in warning_codes(worn)


def test_reliability_is_the_product_of_its_parts():
    peak = untouched().engine_temp_max_C

    worn = lap(car(HEALTHY), calibration=thermal(peak - 5, peak + 5))
    parts = worn.reliability_parts

    assert parts.engine_thermal < 1.0
    assert parts.engine_mechanical == 1.0
    assert worn.reliability_index == pytest.approx(
        parts.engine_thermal * parts.engine_mechanical
    )


def test_a_little_past_the_limit_costs_some_power():
    peak = untouched().engine_temp_max_C

    # The peak lies 2 K past a limit 20 K above the threshold: excess 1.1.
    result = lap(car(HEALTHY), calibration=thermal(peak - 22, peak - 2))

    assert result.retirement_risk == pytest.approx(0.2, abs=1e-6)
    assert result.lap_time_s > untouched().lap_time_s
    assert result.v_max_mps < untouched().v_max_mps
    assert "vehicle_damage" in warning_codes(result)
    assert "retired" not in warning_codes(result)


def test_retirement_is_reported():
    result = lap(car(HEALTHY), calibration=thermal(10.0, 20.0))

    assert result.retirement_risk == 1.0
    assert result.reliability_index == 0.0
    assert {"vehicle_damage", "reliability_low", "retired"} <= warning_codes(result)
    retired = [w for w in result.warnings if w.code == "retired"]
    assert retired[0].severity == "critical"


def test_overtemperature_is_critical_past_the_engine_limit():
    # Without derating, so that the engine stays well past the limit.
    calibration = (
        thermal(10.0, 20.0)
        .with_value("engine.temp_limit_C", 15.0)
        .with_value("engine.derate_slope_pK", 0.0)
    )

    result = lap(car(HEALTHY), calibration=calibration)

    severity = {w.code: w.severity for w in result.warnings}
    assert severity["engine_overtemp"] == "critical"
