"""The not_converged warning (docs/contract.md appendix A.3, docs/decisions/0007 V3)."""

import pytest

from contract_helpers import load_fixture, with_values
from s3_helpers import track_file
from sim_helpers import car, project_calibration


def damaged_car():
    """The low downforce sample with too little cooling: it is lapped twice."""
    from app.schemas import CarSpec

    return CarSpec.model_validate(
        with_values(
            load_fixture("cars/sample_low_downforce.json"),
            {"cooling.radiator_area_m2": 0.6, "cooling.inlet_area_m2": 0.07},
        )
    )


def lap(spec, level: str = "L2"):
    from app.schemas import Track
    from app.sim import LapTest, simulate

    test = LapTest(Track.model_validate(track_file("composite")))
    return simulate(spec, project_calibration(), test, level=level, fidelity="fast")


def unsettled(result) -> list:
    return [w for w in result.warnings if w.code == "not_converged"]


@pytest.fixture
def one_iteration(monkeypatch):
    """A loop that is cut off long before it can settle."""
    import app.sim.lap

    monkeypatch.setattr(app.sim.lap, "_MAX_ITERATIONS", 1)


def test_a_lap_that_settles_has_no_such_warning():
    assert unsettled(lap(car())) == []


def test_a_lap_that_runs_out_of_iterations_says_so(one_iteration):
    (warning,) = unsettled(lap(car()))

    assert warning.severity == "warn"
    assert warning.at_s_m is None


def test_a_damaged_car_gets_the_warning_once(one_iteration):
    result = lap(damaged_car())

    assert result.retirement_risk > 0
    assert len(unsettled(result)) == 1


def test_a_model_without_a_thermal_loop_never_warns(one_iteration):
    assert unsettled(lap(car(), level="L1")) == []


@pytest.mark.parametrize("damaged_first_run", [True, False])
def test_either_of_the_two_runs_of_a_damaged_car_counts(monkeypatch, damaged_first_run):
    """Only one of the two laps is reported as unsettled."""
    import app.sim.api

    run_lap = app.sim.api.run_lap
    calls = []

    def one_run_fails(vehicle, model, path, damage):
        result = run_lap(vehicle, model, path, damage)
        calls.append(damage)
        wanted = 1 if damaged_first_run else 2
        return result._replace(converged=len(calls) != wanted)

    monkeypatch.setattr(app.sim.api, "run_lap", one_run_fails)

    result = lap(damaged_car())

    assert len(calls) == 2
    assert len(unsettled(result)) == 1
