"""Tyre wear, pit stops and the grip a worn tyre loses (docs/decisions/0010 section 13).

A lap stands for the middle of a stint: the tyres are worn by half of it.
"""

import math

import pytest

from s3_helpers import SEEDS, track_file
from sim_helpers import car, project_calibration, stadium, warning_codes

RACE_M = 300_000.0
CAPACITY = "tire.wear_capacity_medium_J"
GRIP_LOSS = "tire.wear_grip_loss"


def lap(spec=None, slug="composite", level="L2", fidelity="fast", **values):
    """A lap of the example car, with calibration values replaced by key."""
    from app.schemas import Track
    from app.sim import LapTest, simulate

    calibration = project_calibration()
    for key, value in values.items():
        calibration = calibration.with_value(key.replace("__", "."), value)
    test = LapTest(Track.model_validate(track_file(slug)))
    return simulate(spec or car(), calibration, test, level=level, fidelity=fidelity)


def shorter_life(result) -> float:
    return min(result.tyre_life_front_m, result.tyre_life_rear_m)


# The formulas


def test_wear_is_the_work_of_the_tyre_per_metre():
    from app.sim.wear import wear_work_Jpm

    work = wear_work_Jpm(
        [1000.0, 3000.0], [10.0, 30.0], [80.0, 115.0],
        temp_opt_C=100.0, hot_margin_K=15.0, hot_doubling_K=25.0,
    )

    assert work == pytest.approx((1000 * 10 + 3000 * 30) / 40)


@pytest.mark.parametrize("above_the_margin, factor", [(25.0, 2.0), (50.0, 4.0)])
def test_a_hot_tyre_wears_faster(above_the_margin, factor):
    from app.sim.wear import wear_work_Jpm

    work = wear_work_Jpm(
        [1000.0], [10.0], [115.0 + above_the_margin],
        temp_opt_C=100.0, hot_margin_K=15.0, hot_doubling_K=25.0,
    )

    assert work == pytest.approx(1000.0 * factor)


def test_the_life_is_the_capacity_over_the_work_per_metre():
    from app.sim.wear import tyre_life_m

    assert tyre_life_m(1.8e9, 12000.0) == pytest.approx(150_000.0)
    assert tyre_life_m(1.8e9, 0.0) is None


@pytest.mark.parametrize(
    "life, stops",
    [
        (None, 1),
        (400_000.0, 1),
        (150_000.0, 1),
        (149_999.0, 2),
        (100_000.0, 2),
        (99_999.0, 3),
        (75_000.0, 3),
        (10_000.0, 3),
    ],
)
def test_the_fewest_stops_whose_stints_the_tyres_cover(life, stops):
    from app.sim.wear import fewest_stops

    assert fewest_stops(life, RACE_M, max_stops=3) == stops


def test_grip_falls_with_the_wear_at_the_middle_of_the_stint():
    from app.sim.wear import grip_factor

    # Half of 150 km is a quarter of a 300 km life.
    assert grip_factor(300_000.0, 150_000.0, 0.12) == pytest.approx(1 - 0.12 / 4)
    assert grip_factor(1_000.0, 150_000.0, 0.12) == pytest.approx(0.88)
    assert grip_factor(None, 150_000.0, 0.12) == 1.0


@pytest.mark.parametrize(
    "life, expected",
    [
        (None, 1.0),
        (200_000.0, 1.0),
        (75_000.0, 1.0),
        # 75 / 50 - 1 = 0.5 of the span of 0.5: at the limit.
        (50_000.0, 0.5),
    ],
)
def test_only_a_tyre_short_of_the_shortest_stint_can_fail(life, expected):
    from app.sim.wear import tyre_reliability

    value = tyre_reliability(
        life, 75_000.0, span=0.5, sharpness=4.0, failure_at_limit=0.5
    )

    assert value == pytest.approx(expected)


# The lap


@pytest.mark.parametrize("slug", SEEDS)
def test_a_lap_reports_the_life_of_its_tyres(slug):
    result = lap(slug=slug)

    assert result.tyre_life_front_m > 0 and result.tyre_life_rear_m > 0
    assert 1 <= result.pit_stops <= 3
    assert result.reliability_parts.tyre_front == 1.0
    assert result.reliability_parts.tyre_rear == 1.0
    assert "tyre_wear" not in warning_codes(result)


@pytest.mark.parametrize("capacity", [4.0e9, 1.9e9, 1.3e9, 0.9e9])
def test_the_stops_match_the_life_of_the_tyres(capacity):
    result = lap(**{"tire__wear_capacity_medium_J": capacity})
    stops, life = result.pit_stops, shorter_life(result)

    if stops < 3:
        assert life >= RACE_M / (stops + 1)
    if stops > 1:
        assert life < RACE_M / stops


def test_less_rubber_means_more_stops():
    stops = [
        lap(**{"tire__wear_capacity_medium_J": value}).pit_stops
        for value in (4.0e9, 1.2e9, 0.7e9)
    ]

    assert stops == [1, 2, 3]


def test_wear_costs_lap_time():
    fresh = lap(**{"tire__wear_grip_loss": 0.0})
    worn = lap()

    assert worn.lap_time_s > fresh.lap_time_s
    assert worn.tyre_life_rear_m > fresh.tyre_life_rear_m  # less grip, less work


def test_tyres_that_never_wear_lose_nothing():
    fresh = lap(**{"tire__wear_grip_loss": 0.0})
    endless = lap(**{"tire__wear_capacity_medium_J": 1e14})

    assert endless.lap_time_s == pytest.approx(fresh.lap_time_s, abs=1e-3)


def test_softer_compounds_wear_out_sooner():
    lives = [
        shorter_life(lap(car({"tires.compound": compound})))
        for compound in ("soft", "medium", "hard")
    ]

    assert lives[0] < lives[1] < lives[2]


def test_tyres_that_cannot_last_a_stint_may_fail():
    result = lap(**{"tire__wear_capacity_medium_J": 4.0e8})
    parts = result.reliability_parts

    assert result.pit_stops == 3
    assert shorter_life(result) < 75_000.0
    assert min(parts.tyre_front, parts.tyre_rear) < 1.0
    assert result.reliability_index == pytest.approx(
        math.prod(
            (
                parts.engine_thermal,
                parts.engine_mechanical,
                parts.tyre_front,
                parts.tyre_rear,
            )
        )
    )
    assert result.retirement_risk == 0.0  # worn tyres do not damage the lap
    assert "tyre_wear" in warning_codes(result)
    (warning,) = [w for w in result.warnings if w.code == "tyre_wear"]
    assert (warning.severity, warning.at_s_m) == ("warn", None)


def test_fast_and_full_laps_agree_on_the_tyre_life():
    fast, full = lap(), lap(fidelity="full")

    assert fast.tyre_life_front_m == pytest.approx(full.tyre_life_front_m, rel=0.05)
    assert fast.tyre_life_rear_m == pytest.approx(full.tyre_life_rear_m, rel=0.05)
    assert fast.pit_stops == full.pit_stops


def test_the_point_mass_model_does_not_wear_tyres():
    result = lap(level="L1")

    assert result.tyre_life_front_m is None and result.tyre_life_rear_m is None
    assert result.pit_stops == 1
    assert result.reliability_parts.tyre_front == 1.0
    assert result.reliability_parts.tyre_rear == 1.0


def test_the_other_tests_run_on_new_tyres():
    from app.sim import CornerTest, StraightTest, simulate

    for test in (CornerTest(), StraightTest(mode="brake")):
        worn = project_calibration().with_value(GRIP_LOSS, 0.5)
        new = project_calibration().with_value(GRIP_LOSS, 0.0)

        assert simulate(car(), worn, test).samples == simulate(car(), new, test).samples


def test_a_short_track_can_be_worn_too():
    from app.sim import LapTest, simulate

    result = simulate(car(), project_calibration(), LapTest(stadium()))

    assert result.tyre_life_rear_m > 0
