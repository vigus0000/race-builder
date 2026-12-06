"""EstimateResult.uncertainty_pct (docs/contract.md section 6, OQ-13).

A damaged car's fast lap is further from its full lap than a healthy car's.
"""

import pytest

from contract_helpers import api_client, example_car, load_fixture, with_values
from s3_helpers import body, calibration, ok, simulate, track_file

HEALTHY_PCT = 0.9
DAMAGED_PCT = 2.9


@pytest.fixture
def client(tmp_path):
    with api_client(tmp_path / "app.db") as client:
        yield client


def damaged_car() -> dict:
    """The low downforce sample with too little cooling: it retires on composite."""
    return with_values(
        load_fixture("cars/sample_low_downforce.json"),
        {"cooling.radiator_area_m2": 0.5, "cooling.inlet_area_m2": 0.06},
    )


def estimate(client, car, base=None) -> dict:
    request = {"car": car, "base": base, "track_slug": "composite"}
    return ok(client.post("/api/estimate", json=request))


def test_the_sample_cars_are_what_the_cases_assume(client):
    healthy = simulate(client, body("lap", car=example_car()))
    damaged = simulate(client, body("lap", car=damaged_car()))

    assert healthy["result"]["retirement_risk"] == 0
    assert damaged["result"]["retirement_risk"] > 0


def test_two_healthy_cars_have_the_small_uncertainty(client):
    assert estimate(client, example_car())["uncertainty_pct"] == HEALTHY_PCT


@pytest.mark.parametrize("role", ["car", "base", "both"])
def test_a_damaged_car_has_the_large_uncertainty(client, role):
    car = damaged_car() if role in ("car", "both") else example_car()
    base = damaged_car() if role in ("base", "both") else None

    assert estimate(client, car, base)["uncertainty_pct"] == DAMAGED_PCT


@pytest.mark.parametrize("mode", ["race"])
@pytest.mark.parametrize("slug", ["speedway", "composite", "twisty"])
def test_the_large_uncertainty_covers_a_damaged_car(slug, mode):
    from app.schemas import CarSpec, Track
    from app.sim import LapTest, simulate as run

    car = CarSpec.model_validate(damaged_car())
    test = LapTest(Track.model_validate(track_file(slug)), fuel_mode=mode)

    full = run(car, calibration(), test).lap_time_s
    fast = run(car, calibration(), test, fidelity="fast").lap_time_s

    assert abs(fast - full) / full * 100 <= DAMAGED_PCT
