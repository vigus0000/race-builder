"""Track contract: docs/contract.md section 4."""

import math

import pytest

from contract_helpers import (
    above,
    assert_track_rejected,
    below,
    circle_track,
    load_fixture,
    validate_track,
    with_values,
    without,
)

ARRAYS = ["x_m", "y_m", "curvature_1pm", "grade", "bank_rad", "friction_scale"]


def open_track() -> dict:
    """Not closed, so single values can change without breaking closure."""
    return with_values(circle_track(), {"closed": False})


def sectors(*starts: float) -> list[dict]:
    return [{"name": f"S{i + 1}", "start_s_m": s} for i, s in enumerate(starts)]


def test_fixture_track_is_valid():
    track = validate_track(load_fixture("tracks/circle.json"))

    assert track.length_m == 80.0


@pytest.mark.parametrize("direction", [1, -1], ids=["left", "right"])
def test_closed_circle_is_valid_in_both_directions(direction):
    validate_track(circle_track(direction=direction))


@pytest.mark.parametrize("path", list(circle_track()))
def test_every_field_is_required(path):
    assert_track_rejected(without(circle_track(), path))


@pytest.mark.parametrize("path", ["", "sectors.0"])
def test_unknown_field_is_rejected(path):
    data = circle_track()
    target = data["sectors"][0] if path else data
    target["unknown_field"] = 1

    assert_track_rejected(data)


@pytest.mark.parametrize("name", ARRAYS)
def test_arrays_must_have_equal_length(name):
    data = open_track()
    data[name] = data[name][:-1]

    assert_track_rejected(data)


def test_at_least_twenty_samples():
    validate_track(circle_track(n=20))
    assert_track_rejected(circle_track(n=19))


def test_sample_spacing_limits():
    validate_track(circle_track(n=100, ds=0.5))
    validate_track(circle_track(n=40, ds=5.0))
    assert_track_rejected(circle_track(n=100, ds=below(0.5)))
    assert_track_rejected(circle_track(n=40, ds=above(5.0)))


@pytest.mark.parametrize(
    "name, low, high",
    [
        ("curvature_1pm", -0.2, 0.2),
        ("grade", -0.3, 0.3),
        ("bank_rad", -0.5, 0.5),
        ("friction_scale", 0.5, 1.5),
    ],
)
def test_array_value_limits(name, low, high):
    validate_track(with_values(open_track(), {f"{name}.3": low}))
    validate_track(with_values(open_track(), {f"{name}.3": high}))
    assert_track_rejected(with_values(open_track(), {f"{name}.3": below(low)}))
    assert_track_rejected(with_values(open_track(), {f"{name}.3": above(high)}))


@pytest.mark.parametrize("name", ARRAYS)
@pytest.mark.parametrize("bad", [math.nan, math.inf, "0.0"], ids=["nan", "inf", "string"])
def test_arrays_reject_non_numbers(name, bad):
    assert_track_rejected(with_values(open_track(), {f"{name}.3": bad}))


@pytest.mark.parametrize("slug", ["a", "silver-1", "a" * 40])
def test_slug_accepted(slug):
    validate_track(with_values(circle_track(), {"slug": slug}))


@pytest.mark.parametrize("slug", ["", "a" * 41, "Silver", "a_b", "a b", "abc\n"])
def test_slug_rejected(slug):
    assert_track_rejected(with_values(circle_track(), {"slug": slug}))


def test_name_length_limits():
    validate_track(with_values(circle_track(), {"name": "x"}))
    validate_track(with_values(circle_track(), {"name": "x" * 60}))
    assert_track_rejected(with_values(circle_track(), {"name": ""}))
    assert_track_rejected(with_values(circle_track(), {"name": "x" * 61}))


@pytest.mark.parametrize("source", ["", "   "], ids=["empty", "blank"])
def test_source_must_not_be_empty(source):
    assert_track_rejected(with_values(circle_track(), {"source": source}))


@pytest.mark.parametrize("value", ["low", "mid", "high"])
def test_downforce_class_accepted(value):
    validate_track(with_values(circle_track(), {"downforce_class": value}))


@pytest.mark.parametrize(
    "path, value",
    [("downforce_class", "medium"), ("closed", "true"), ("schema_version", 2)],
)
def test_other_illegal_values_rejected(path, value):
    assert_track_rejected(with_values(circle_track(), {path: value}))


@pytest.mark.parametrize(
    "starts", [(0.0, 40.0), (0.0, 10.0, 20.0, 30.0, below(80.0))], ids=["two", "five"]
)
def test_sectors_accepted(starts):
    validate_track(with_values(circle_track(), {"sectors": sectors(*starts)}))


@pytest.mark.parametrize(
    "starts",
    [
        (0.0,),
        (0.0, 10.0, 20.0, 30.0, 40.0, 50.0),
        (1.0, 40.0),
        (0.0, 40.0, 40.0),
        (0.0, 40.0, 30.0),
        (0.0, 80.0),
    ],
    ids=["one", "six", "not-from-zero", "equal", "decreasing", "at-length"],
)
def test_sectors_rejected(starts):
    assert_track_rejected(with_values(circle_track(), {"sectors": sectors(*starts)}))


def with_total_turn_error(error_rad: float) -> dict:
    data = circle_track()
    scale = 1.0 - error_rad / (2 * math.pi)
    data["curvature_1pm"] = [k * scale for k in data["curvature_1pm"]]
    return data


def test_closed_track_curvature_must_add_up_to_a_full_turn():
    validate_track(with_total_turn_error(0.04))
    validate_track(with_total_turn_error(-0.04))
    assert_track_rejected(with_total_turn_error(0.06))
    assert_track_rejected(with_total_turn_error(-0.06))


def test_closed_track_must_end_near_its_start():
    data = circle_track()
    data["x_m"][-1] = data["x_m"][0] - 2.5  # farther than ds_m = 2.0
    data["y_m"][-1] = data["y_m"][0]

    assert_track_rejected(data)


def test_open_track_has_no_closure_rules():
    data = open_track()
    data["curvature_1pm"] = [0.0] * len(data["curvature_1pm"])
    data["x_m"][-1] = 1000.0

    validate_track(data)
