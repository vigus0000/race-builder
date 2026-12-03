"""Direction of change, over a range of cars."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from sim_helpers import (
    LEVELS,
    MAX_COOLING,
    PROPERTY,
    car,
    corner_speed,
    lap,
    top_speed,
)


@pytest.mark.parametrize("level", LEVELS)
@PROPERTY
@given(angle=st.floats(2.0, 20.0), extra=st.floats(3.0, 15.0))
def test_more_downforce_is_faster_in_corners_and_slower_on_straights(level, angle, extra):
    def with_wings(degrees):
        return car(
            {"aero.front_wing.angle_deg": degrees, "aero.rear_wing.angle_deg": degrees}
        )

    low, high = with_wings(angle), with_wings(angle + extra)

    # A 100 m corner is grip limited; at 150 m the car is nearly flat out and
    # extra drag costs more than extra downforce gains (docs/decisions/0004).
    assert corner_speed(high, 100.0, level) > corner_speed(low, 100.0, level)
    # Both cars can sit on the same rev limiter, where only rounding differs.
    assert top_speed(high, level) <= top_speed(low, level) + 0.01


@pytest.mark.parametrize("level", LEVELS)
@PROPERTY
@given(ballast=st.floats(20.0, 150.0))
def test_more_mass_gives_a_slower_lap(level, ballast):
    base = lap(car(), level)
    # Ballast at the centre of gravity changes the mass and nothing else.
    placement = {
        "weight.ballast_x_frac": 1.0 - base.summary.weight_front_frac,
        "weight.ballast_height_m": base.summary.cg_height_m,
    }

    light = lap(car(placement), level)
    heavy = lap(car({**placement, "weight.ballast_mass_kg": ballast}), level)

    assert heavy.summary.total_mass_kg == pytest.approx(
        light.summary.total_mass_kg + ballast
    )
    assert heavy.lap_time_s > light.lap_time_s


@PROPERTY
@given(boost=st.floats(1.3, 2.4), extra=st.floats(0.3, 1.0))
def test_more_power_gives_higher_engine_temperature(boost, extra):
    def boosted(ratio):
        return car(
            {
                "power_unit.boost_ratio": ratio,
                "power_unit.max_rpm": 12000.0,
                **MAX_COOLING,
            }
        )

    low, high = lap(boosted(boost)), lap(boosted(boost + extra))

    assert high.summary.peak_power_W > low.summary.peak_power_W
    assert high.engine_temp_max_C > low.engine_temp_max_C


@pytest.mark.parametrize("level", LEVELS)
def test_more_radiator_area_costs_drag_and_mass(level):
    small = lap(car({"cooling.radiator_area_m2": 0.2}), level).summary
    large = lap(car({"cooling.radiator_area_m2": 1.2}), level).summary

    assert large.drag_ref_N > small.drag_ref_N
    assert large.total_mass_kg > small.total_mass_kg
