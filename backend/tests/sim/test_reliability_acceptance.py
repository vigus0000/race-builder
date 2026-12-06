"""What the player should see (docs/decisions/0010, agreed 2026-12-04):
ordinary designs are reliable, only extreme ones break.
"""

import random

import pytest

from contract_helpers import example_car, load_fixture, with_values
from s3_helpers import SEEDS, track_file
from sim_helpers import STRESSED, car, project_calibration


def lap(spec, slug: str = "composite", fidelity: str = "fast"):
    from app.schemas import Track
    from app.sim import LapTest, simulate

    test = LapTest(Track.model_validate(track_file(slug)))
    return simulate(spec, project_calibration(), test, fidelity=fidelity)


@pytest.mark.parametrize("slug", SEEDS)
@pytest.mark.parametrize(
    "name",
    ["example", "sample_low_downforce", "sample_mid_downforce", "sample_high_downforce"],
)
def test_the_shipped_cars_are_fully_reliable(name, slug):
    from app.schemas import CarSpec

    result = lap(CarSpec.model_validate(load_fixture(f"cars/{name}.json")), slug)

    assert result.reliability_index == 1.0
    assert result.retirement_risk == 0.0


@pytest.mark.parametrize(
    "key, factor",
    [
        ("cooling.radiator_area_m2", 0.75),
        ("cooling.inlet_area_m2", 0.75),
        ("power_unit.displacement_m3", 1.25),
        ("power_unit.boost_ratio", 1.25),
        ("power_unit.max_rpm", 1.25),
    ],
)
def test_one_setting_a_quarter_off_does_no_damage(key, factor):
    block, name = key.split(".")

    result = lap(car({key: example_car()[block][name] * factor}))

    assert result.retirement_risk == 0.0
    assert result.reliability_index > 0.9


def test_designs_near_the_example_car_hold_up():
    base = example_car()
    keys = [
        "power_unit.displacement_m3",
        "power_unit.boost_ratio",
        "power_unit.max_rpm",
        "cooling.radiator_area_m2",
        "cooling.inlet_area_m2",
        "aero.rear_wing.angle_deg",
        "aero.frontal_area_m2",
    ]

    def value(key):
        node = base
        for part in key.split("."):
            node = node[part]
        return node

    draw = random.Random(1)
    for _ in range(12):
        changes = {key: value(key) * draw.uniform(0.85, 1.15) for key in keys}
        result = lap(car(changes))
        assert result.retirement_risk == 0.0, changes
        assert result.reliability_index > 0.8, changes


def test_an_extreme_design_retires():
    result = lap(car(STRESSED))

    assert result.retirement_risk == 1.0
    assert result.reliability_index == 0.0


@pytest.mark.parametrize("slug", ["speedway", "composite"])
def test_fast_and_full_laps_agree_on_the_engine_temperature(slug):
    """Engine heat is taken in the middle of each segment, so that the long
    segments of a fast lap do not read cold.
    """
    full = lap(car(), slug, "full").engine_temp_max_C
    fast = lap(car(), slug, "fast").engine_temp_max_C

    assert abs(full - fast) < 1.5
