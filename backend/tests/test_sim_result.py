"""SimResult contract: docs/contract.md sections 5.2 to 5.4 and appendix A.

The fixtures are hand written; no simulation is involved.
"""

import math

import pytest

from contract_helpers import (
    assert_result_rejected,
    load_fixture,
    validate_result,
    with_values,
    without,
)

KINDS = ["lap", "straight", "corner", "wind"]
TIMED_KINDS = ["lap", "straight", "corner"]
SAMPLE_ARRAYS = [
    "s_m",
    "t_s",
    "x_m",
    "y_m",
    "v_mps",
    "gear",
    "rpm",
    "throttle",
    "brake",
    "ax_g",
    "ay_g",
    "fz_front_N",
    "fz_rear_N",
    "tire_temp_front_C",
    "tire_temp_rear_C",
    "engine_temp_C",
    "brake_temp_C",
    "ers_soc",
    "drive_state",
]
WIND_ARRAYS = [
    "speed_mps",
    "downforce_N",
    "drag_N",
    "balance_front_frac",
    "lift_drag_ratio",
]
WARNING_CODES = [
    "engine_overtemp",
    "tire_overtemp",
    "tire_cold",
    "brake_fade",
    "power_derate",
    "ers_depleted",
    "traction_limited",
    "reliability_low",
]


def result(kind: str) -> dict:
    return load_fixture(f"results/{kind}.json")


def warning(**changes) -> dict:
    return {"code": "tire_cold", "at_s_m": 1.0, "severity": "info", **changes}


@pytest.mark.parametrize("kind", KINDS)
def test_fixture_result_is_valid_and_dumps_unchanged(kind):
    data = result(kind)

    assert validate_result(data).model_dump(mode="json") == data


@pytest.mark.parametrize(
    "kind, path", [(kind, path) for kind in KINDS for path in result(kind)]
)
def test_every_field_is_required(kind, path):
    assert_result_rejected(without(result(kind), path))


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("name", ["elapsed_ms", "created_at"])
def test_timing_and_other_unknown_fields_are_rejected(kind, name):
    assert_result_rejected({**result(kind), name: 1})


@pytest.mark.parametrize(
    "path, value",
    [
        ("schema_version", 2),
        ("test_type", "drag"),
        ("fidelity", "medium"),
        ("model_version", "sim-L2-0.1.0"),
        ("model_version", "sim-L2-0.1.0+cal.1A2B3C4D"),
        ("model_version", "sim-L2-0.1.0+cal.1a2b3c4"),
        ("spec_hash", "abc"),
        ("summary.weight_front_frac", 1.1),
        ("summary.weight_front_frac", -0.1),
        ("summary.total_mass_kg", math.nan),
    ],
)
def test_illegal_common_values_rejected(path, value):
    assert_result_rejected(with_values(result("lap"), {path: value}))


@pytest.mark.parametrize("code", WARNING_CODES)
def test_warning_codes_accepted(code):
    validate_result(with_values(result("lap"), {"warnings": [warning(code=code)]}))


@pytest.mark.parametrize(
    "bad",
    [
        warning(code="unknown"),
        warning(severity="fatal"),
        warning(message="free text"),
    ],
    ids=["code", "severity", "free-text"],
)
def test_illegal_warnings_rejected(bad):
    assert_result_rejected(with_values(result("lap"), {"warnings": [bad]}))


def test_wind_warning_has_no_position():
    assert_result_rejected(with_values(result("wind"), {"warnings": [warning()]}))


def test_lap_needs_a_track():
    assert_result_rejected(with_values(result("lap"), {"track_slug": None}))


@pytest.mark.parametrize("kind", ["straight", "corner", "wind"])
def test_only_lap_has_a_track(kind):
    assert_result_rejected(with_values(result(kind), {"track_slug": "test-circle"}))


@pytest.mark.parametrize("name", SAMPLE_ARRAYS)
def test_sample_arrays_have_equal_length(name):
    data = result("lap")
    data["samples"][name] = data["samples"][name][:-1]

    assert_result_rejected(data)


@pytest.mark.parametrize("name", SAMPLE_ARRAYS)
def test_sample_arrays_are_required(name):
    assert_result_rejected(without(result("lap"), f"samples.{name}"))


@pytest.mark.parametrize("name", SAMPLE_ARRAYS)
@pytest.mark.parametrize("bad", [math.nan, math.inf], ids=["nan", "inf"])
def test_sample_values_are_finite(name, bad):
    assert_result_rejected(with_values(result("lap"), {f"samples.{name}.1": bad}))


def test_at_least_two_samples():
    data = result("straight")
    data["samples"] = {name: values[:1] for name, values in data["samples"].items()}
    data["duration_s"] = 0.0

    assert_result_rejected(data)


@pytest.mark.parametrize("kind", TIMED_KINDS)
def test_distance_must_increase(kind):
    data = result(kind)
    data["samples"]["s_m"][1] = data["samples"]["s_m"][0]

    assert_result_rejected(data)


@pytest.mark.parametrize(
    "changes",
    [
        {"samples.t_s.0": 0.5},
        {"samples.t_s.2": 1.0},
        {"samples.t_s.2": 0.5},
    ],
    ids=["does-not-start-at-zero", "equal", "decreasing"],
)
def test_time_starts_at_zero_and_increases(changes):
    assert_result_rejected(with_values(result("lap"), changes))


@pytest.mark.parametrize(
    "path, value",
    [
        ("samples.v_mps.1", -0.1),
        ("samples.gear.1", -1),
        ("samples.gear.1", 1.5),
        ("samples.throttle.1", 1.1),
        ("samples.throttle.1", -0.1),
        ("samples.brake.2", 1.1),
        ("samples.brake.3", -0.1),
        ("samples.ers_soc.1", 1.1),
        ("samples.ers_soc.1", -0.1),
        ("samples.drive_state.1", 4),
        ("samples.drive_state.1", -1),
    ],
)
def test_sample_value_limits(path, value):
    assert_result_rejected(with_values(result("lap"), {path: value}))


def test_throttle_and_brake_are_never_used_together():
    assert_result_rejected(with_values(result("lap"), {"samples.brake.1": 0.1}))


def test_lap_time_is_the_last_sample_time():
    data = with_values(
        result("lap"), {"lap_time_s": 3.5, "sector_times_s": [1.0, 2.5]}
    )

    assert_result_rejected(data)


def test_sector_times_add_up_to_the_lap_time():
    validate_result(with_values(result("lap"), {"sector_times_s": [1.0, 2.0 + 5e-10]}))
    assert_result_rejected(
        with_values(result("lap"), {"sector_times_s": [1.0, 2.0 + 2e-9]})
    )


@pytest.mark.parametrize("value", [-0.1, 1.1])
def test_reliability_index_is_a_fraction(value):
    assert_result_rejected(with_values(result("lap"), {"reliability_index": value}))


def test_braking_deceleration_is_not_negative():
    assert_result_rejected(with_values(result("lap"), {"ax_brake_max_g": -1.0}))


def test_straight_duration_is_the_last_sample_time():
    assert_result_rejected(with_values(result("straight"), {"duration_s": 2.5}))


def test_straight_mode():
    validate_result(with_values(result("straight"), {"mode": "brake"}))
    assert_result_rejected(with_values(result("straight"), {"mode": "coast"}))


@pytest.mark.parametrize("value", ["understeer", "neutral", "oversteer"])
def test_corner_balance_accepted(value):
    validate_result(with_values(result("corner"), {"balance": value}))


def test_corner_balance_rejected():
    assert_result_rejected(with_values(result("corner"), {"balance": "loose"}))


@pytest.mark.parametrize("name", WIND_ARRAYS)
def test_wind_arrays_have_equal_length(name):
    data = result("wind")
    data[name] = data[name][:-1]

    assert_result_rejected(data)


def test_wind_has_no_samples():
    assert_result_rejected({**result("wind"), "samples": result("lap")["samples"]})
