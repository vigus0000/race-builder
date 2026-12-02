"""CarSpec contract: docs/contract.md sections 1, 3 and 12."""

import json
import math

import pytest

from contract_helpers import (
    CAR_FIXTURES,
    above,
    assert_car_rejected,
    below,
    example_car,
    get_value,
    load_fixture,
    validate_car,
    with_values,
    without,
)

OBJECT_PATHS = [
    "power_unit",
    "aero",
    "aero.front_wing",
    "aero.rear_wing",
    "chassis",
    "tires",
    "brakes",
    "cooling",
    "weight",
    "livery",
]


def leaf_and_object_paths(data: dict, prefix: str = "") -> list[str]:
    paths = []
    for key, value in data.items():
        path = f"{prefix}{key}"
        paths.append(path)
        if isinstance(value, dict):
            paths.extend(leaf_and_object_paths(value, f"{path}."))
    return paths


ALL_PATHS = leaf_and_object_paths(example_car())

INT_RANGES = [
    ("power_unit.cylinders", 6, 10),
    ("aero.front_wing.elements", 1, 5),
    ("aero.rear_wing.elements", 1, 5),
    ("livery.number", 0, 99),
]

# (path, minimum, maximum, other values needed at the minimum, at the maximum)
FLOAT_RANGES = [
    ("power_unit.displacement_m3", 0.0005, 0.012, {}, {}),
    ("power_unit.boost_ratio", 1.0, 4.0, {"power_unit.aspiration": "na"}, {}),
    ("power_unit.max_rpm", 4000.0, 22000.0, {}, {}),
    ("power_unit.ers_capacity_J", 0.0, 5e7, {"power_unit.ers_power_W": 0.0}, {}),
    ("power_unit.ers_power_W", 0.0, 1.5e6, {"power_unit.ers_capacity_J": 0.0}, {}),
    ("aero.front_wing.angle_deg", 0.0, 45.0, {}, {}),
    ("aero.front_wing.area_m2", 0.05, 1.5, {}, {}),
    ("aero.rear_wing.angle_deg", 0.0, 45.0, {}, {}),
    ("aero.rear_wing.area_m2", 0.05, 1.5, {}, {}),
    ("aero.diffuser_angle_deg", 0.0, 30.0, {}, {}),
    (
        "aero.ride_height_front_m",
        0.01,
        0.15,
        {"aero.ride_height_rear_m": 0.05},
        {"aero.ride_height_rear_m": 0.15},
    ),
    (
        "aero.ride_height_rear_m",
        0.01,
        0.20,
        {"aero.ride_height_front_m": 0.05},
        {"aero.ride_height_front_m": 0.15},
    ),
    ("aero.frontal_area_m2", 0.6, 2.5, {}, {}),
    (
        "chassis.wheelbase_m",
        2.0,
        4.5,
        {"chassis.track_front_m": 1.5, "chassis.track_rear_m": 1.5},
        {},
    ),
    ("chassis.track_front_m", 1.2, 2.4, {}, {}),
    ("chassis.track_rear_m", 1.2, 2.4, {}, {}),
    ("chassis.spring_rate_front_Npm", 2e4, 8e5, {}, {}),
    ("chassis.spring_rate_rear_Npm", 2e4, 8e5, {}, {}),
    ("chassis.damper_rate_front_Nspm", 1e3, 5e4, {}, {}),
    ("chassis.damper_rate_rear_Nspm", 1e3, 5e4, {}, {}),
    ("chassis.arb_front_Nm_per_rad", 0.0, 2e5, {}, {}),
    ("chassis.arb_rear_Nm_per_rad", 0.0, 2e5, {}, {}),
    ("tires.width_m", 0.20, 0.55, {}, {}),
    ("tires.rolling_radius_m", 0.25, 0.45, {}, {}),
    ("brakes.disc_diameter_m", 0.20, 0.45, {}, {}),
    ("brakes.bias_front", 0.3, 0.8, {}, {}),
    ("cooling.radiator_area_m2", 0.05, 1.5, {}, {}),
    ("cooling.inlet_area_m2", 0.005, 0.15, {}, {}),
    ("weight.ballast_mass_kg", 0.0, 200.0, {}, {}),
    ("weight.ballast_x_frac", 0.0, 1.0, {}, {}),
    ("weight.ballast_height_m", 0.05, 1.0, {}, {}),
]

FLOAT_PATHS = [row[0] for row in FLOAT_RANGES] + ["power_unit.gear_ratios.0"]
INT_PATHS = [row[0] for row in INT_RANGES]

ENUMS = {
    "power_unit.aspiration": ["na", "turbo"],
    "chassis.monocoque_material": ["aluminium", "carbon_composite", "titanium"],
    "chassis.suspension_type": ["pushrod", "pullrod"],
    "tires.compound": ["soft", "medium", "hard"],
    "brakes.material": ["steel", "carbon_carbon"],
    "livery.pattern": ["solid", "stripe", "checker", "gradient"],
}


@pytest.mark.parametrize("name", CAR_FIXTURES)
def test_fixture_cars_are_valid_and_dump_unchanged(name):
    data = load_fixture(name)

    car = validate_car(data)

    assert car.model_dump(mode="json") == data


def test_integers_given_for_float_fields_are_dumped_as_floats():
    data = with_values(
        example_car(),
        {"power_unit.max_rpm": 15000, "weight.ballast_mass_kg": 100},
    )

    text = validate_car(data).model_dump_json()

    assert '"max_rpm":15000.0' in text
    assert '"ballast_mass_kg":100.0' in text


@pytest.mark.parametrize("path", ["", *OBJECT_PATHS])
def test_unknown_field_is_rejected(path):
    data = example_car()
    target = get_value(data, path) if path else data
    target["unknown_field"] = 1

    assert_car_rejected(data)


@pytest.mark.parametrize(
    "path", ["tires.front_width_m", "tires.rear_width_m", "weight.fuel_mass_kg"]
)
def test_field_removed_in_v0_2_is_rejected_as_unknown(path):
    from pydantic import ValidationError

    section, name = path.split(".")
    data = example_car()
    data[section][name] = 0.3

    with pytest.raises(ValidationError) as caught:
        validate_car(data)

    assert [(error["type"], error["loc"]) for error in caught.value.errors()] == [
        ("extra_forbidden", (section, name))
    ]


@pytest.mark.parametrize("path", ALL_PATHS)
def test_every_field_is_required(path):
    assert_car_rejected(without(example_car(), path))


@pytest.mark.parametrize("path, low, high", INT_RANGES)
def test_integer_range_limits(path, low, high):
    validate_car(with_values(example_car(), {path: low}))
    validate_car(with_values(example_car(), {path: high}))
    assert_car_rejected(with_values(example_car(), {path: low - 1}))
    assert_car_rejected(with_values(example_car(), {path: high + 1}))


@pytest.mark.parametrize("path, low, high, at_low, at_high", FLOAT_RANGES)
def test_float_range_limits(path, low, high, at_low, at_high):
    base_low = with_values(example_car(), at_low)
    base_high = with_values(example_car(), at_high)

    validate_car(with_values(base_low, {path: low}))
    validate_car(with_values(base_high, {path: high}))
    assert_car_rejected(with_values(base_low, {path: below(low)}))
    assert_car_rejected(with_values(base_high, {path: above(high)}))


@pytest.mark.parametrize(
    "ratios",
    [
        [3.0, 2.0, 1.0],
        [30.0, 2.0, 1.5],
        [12.0, 11.0, 10.0, 9.0, 8.0, 7.0, 6.0, 5.0, 4.0, 3.0],
    ],
)
def test_gear_ratio_limits_accepted(ratios):
    validate_car(with_values(example_car(), {"power_unit.gear_ratios": ratios}))


@pytest.mark.parametrize(
    "ratios",
    [
        [],
        [3.0, 2.0],
        [13.0, 12.0, 11.0, 10.0, 9.0, 8.0, 7.0, 6.0, 5.0, 4.0, 3.0],
        [3.0, 2.0, below(1.0)],
        [above(30.0), 2.0, 1.5],
    ],
)
def test_gear_ratio_limits_rejected(ratios):
    assert_car_rejected(with_values(example_car(), {"power_unit.gear_ratios": ratios}))


@pytest.mark.parametrize(
    "changes",
    [
        {"power_unit.aspiration": "na", "power_unit.boost_ratio": 1.0},
        {"power_unit.aspiration": "turbo", "power_unit.boost_ratio": above(1.0)},
        {"power_unit.gear_ratios": [3.0, 2.0, below(2.0)]},
        {"power_unit.ers_capacity_J": 0.0, "power_unit.ers_power_W": 0.0},
        {"power_unit.ers_capacity_J": 1.0, "power_unit.ers_power_W": 1.0},
        {"aero.ride_height_front_m": 0.05, "aero.ride_height_rear_m": 0.15},
        # Exactly 0.10 in decimal, although the float difference is 0.10000000000000002.
        {"aero.ride_height_front_m": 0.071, "aero.ride_height_rear_m": 0.171},
        {"aero.ride_height_front_m": 0.12, "aero.ride_height_rear_m": 0.03},
        {"chassis.wheelbase_m": 2.0, "chassis.track_front_m": below(2.0)},
        {"unlocks": []},
    ],
    ids=[
        "C1-na",
        "C1-turbo",
        "C2",
        "C3-no-ers",
        "C3-ers",
        "C4",
        "C4-decimal-limit",
        "C4-front-higher",
        "C5",
        "C6",
    ],
)
def test_cross_field_rules_accept(changes):
    base = with_values(example_car(), {"chassis.track_rear_m": 1.5})

    validate_car(with_values(base, changes))


@pytest.mark.parametrize(
    "changes",
    [
        {"power_unit.aspiration": "na", "power_unit.boost_ratio": above(1.0)},
        {"power_unit.aspiration": "turbo", "power_unit.boost_ratio": 1.0},
        {"power_unit.gear_ratios": [3.0, 2.0, 2.0]},
        {"power_unit.gear_ratios": [3.0, 2.0, 2.5]},
        {"power_unit.ers_capacity_J": 0.0, "power_unit.ers_power_W": 1.0},
        {"power_unit.ers_capacity_J": 1.0, "power_unit.ers_power_W": 0.0},
        {"aero.ride_height_front_m": 0.04, "aero.ride_height_rear_m": 0.1401},
        {"aero.ride_height_front_m": 0.15, "aero.ride_height_rear_m": 0.04},
        {"chassis.wheelbase_m": 2.0, "chassis.track_front_m": 2.0},
        {"chassis.wheelbase_m": 2.2, "chassis.track_rear_m": 2.3},
        {"unlocks": ["fan_car"]},
        {"unlocks": ["fan_car", "fan_car"]},
    ],
    ids=[
        "C1-na-boosted",
        "C1-turbo-without-boost",
        "C2-equal",
        "C2-increasing",
        "C3-power-without-capacity",
        "C3-capacity-without-power",
        "C4-rear-higher",
        "C4-front-higher",
        "C5-front",
        "C5-rear",
        "C6-not-empty",
        "C6-duplicate",
    ],
)
def test_cross_field_rules_reject(changes):
    base = with_values(example_car(), {"chassis.track_rear_m": 1.5})

    assert_car_rejected(with_values(base, changes))


@pytest.mark.parametrize(
    "path, value", [(path, value) for path, values in ENUMS.items() for value in values]
)
def test_enum_values_accepted(path, value):
    changes = {path: value}
    if path == "power_unit.aspiration" and value == "na":
        changes["power_unit.boost_ratio"] = 1.0

    validate_car(with_values(example_car(), changes))


@pytest.mark.parametrize("path", ENUMS)
@pytest.mark.parametrize("bad", ["unknown", "UPPERCASE_OF_VALID", "", 1])
def test_illegal_enum_values_rejected(path, bad):
    if bad == "UPPERCASE_OF_VALID":
        bad = get_value(example_car(), path).upper()

    assert_car_rejected(with_values(example_car(), {path: bad}))


@pytest.mark.parametrize("path", FLOAT_PATHS)
@pytest.mark.parametrize(
    "bad",
    [math.nan, math.inf, -math.inf, "AS_STRING", True, None],
    ids=["nan", "inf", "-inf", "string", "bool", "null"],
)
def test_float_fields_reject_non_numbers(path, bad):
    if bad == "AS_STRING":
        bad = json.dumps(get_value(example_car(), path))

    assert_car_rejected(with_values(example_car(), {path: bad}))


@pytest.mark.parametrize("path", INT_PATHS)
@pytest.mark.parametrize(
    "bad", ["3", 2.5, True, None], ids=["string", "fraction", "bool", "null"]
)
def test_integer_fields_reject_non_integers(path, bad):
    assert_car_rejected(with_values(example_car(), {path: bad}))


@pytest.mark.parametrize("bad", [0, 2, "1", True])
def test_schema_version_must_be_the_integer_one(bad):
    assert_car_rejected(with_values(example_car(), {"schema_version": bad}))


@pytest.mark.parametrize("path", ["livery.primary_color", "livery.secondary_color"])
def test_uppercase_color_is_stored_lowercase(path):
    car = validate_car(with_values(example_car(), {path: "#AbCdEf"}))

    assert get_value(car.model_dump(mode="json"), path) == "#abcdef"


@pytest.mark.parametrize("path", ["livery.primary_color", "livery.secondary_color"])
@pytest.mark.parametrize(
    "bad",
    ["d4202a", "#fff", "#d4202a00", "#gggggg", "red", " #d4202a", "#d4202a\n", ""],
)
def test_invalid_color_rejected(path, bad):
    assert_car_rejected(with_values(example_car(), {path: bad}))
