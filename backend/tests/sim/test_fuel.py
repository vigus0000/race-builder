"""Start fuel is computed, never entered (OQ-12)."""

import pytest

from sim_helpers import LEVELS, all_tests, car, lap, run, stadium

MODES = ["race", "final_lap"]


def test_fuel_distances():
    from app.sim.constants import FINAL_LAP_DISTANCE_M, RACE_DISTANCE_M

    assert RACE_DISTANCE_M == 300_000.0
    assert FINAL_LAP_DISTANCE_M == 6_250.0


def test_race_fuel_is_the_default():
    from app.sim import CornerTest, LapTest, StraightTest, WindTest

    tests = [LapTest(stadium()), StraightTest(), CornerTest(), WindTest()]

    assert [test.fuel_mode for test in tests] == ["race"] * 4


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("mode", MODES)
def test_every_test_type_starts_with_the_same_fuel(level, mode):
    summaries = [run(car(), test, level).summary for test in all_tests(mode).values()]

    assert summaries[0].fuel_mass_kg > 0
    assert len({s.fuel_mass_kg for s in summaries}) == 1
    assert len({s.total_mass_kg for s in summaries}) == 1


@pytest.mark.parametrize("level", LEVELS)
def test_fuel_is_proportional_to_distance(level):
    race = lap(car(), level, "race").summary
    final = lap(car(), level, "final_lap").summary

    assert race.fuel_mass_kg / final.fuel_mass_kg == pytest.approx(48.0)
    assert race.total_mass_kg - final.total_mass_kg == pytest.approx(
        race.fuel_mass_kg - final.fuel_mass_kg
    )


@pytest.mark.parametrize("level", LEVELS)
def test_race_fuel_makes_the_lap_slower(level):
    assert lap(car(), level, "race").lap_time_s > lap(car(), level, "final_lap").lap_time_s


@pytest.mark.parametrize("level", LEVELS)
def test_more_cylinders_burn_more_fuel(level):
    fuel = [
        lap(car({"power_unit.cylinders": n}), level, "race").summary.fuel_mass_kg
        for n in (6, 8, 10)
    ]

    assert fuel[0] < fuel[1] < fuel[2]


def test_unknown_fuel_mode_is_rejected():
    with pytest.raises(ValueError):
        run(car(), all_tests("empty")["wind"])
