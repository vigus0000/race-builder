"""Metrics.ay_max_g comes from the 100 m corner test (docs/decisions/0007, V1)."""

import pytest

from contract_helpers import api_client, example_car
from s3_helpers import body, calibration, count_runs, ok, simulate, track_file, wings
from sim_helpers import car as car_spec


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "app.db"


@pytest.fixture
def client(db_path):
    with api_client(db_path) as client:
        yield client


def estimate(client, car=None, track_slug="composite", base=None) -> dict:
    request = {"car": car or example_car(), "base": base, "track_slug": track_slug}
    return ok(client.post("/api/estimate", json=request))


def more_wing(degrees: float) -> dict:
    """The example car (12 and 15 degrees) with both wings raised."""
    from contract_helpers import with_values

    return with_values(
        example_car(),
        {
            "aero.front_wing.angle_deg": 12.0 + degrees,
            "aero.rear_wing.angle_deg": 15.0 + degrees,
        },
    )


def test_metrics_take_the_lateral_g_from_the_corner_test():
    from app.schemas import Track
    from app.services.estimate import metrics_from_results
    from app.sim import CornerTest, LapTest, StraightTest, simulate as run

    spec = car_spec()
    lap = run(spec, calibration(), LapTest(Track.model_validate(track_file("composite"))))
    brake = run(spec, calibration(), StraightTest(mode="brake"))
    corner = run(spec, calibration(), CornerTest())

    metrics = metrics_from_results(lap, brake, corner)

    assert metrics.ay_max_g == corner.ay_max_g
    assert metrics.ay_max_g != lap.ay_max_g
    assert metrics.v_max_mps == lap.v_max_mps


def test_the_estimate_uses_a_fast_100_m_corner(client):
    response = estimate(client)

    corner = simulate(
        client,
        body("corner", fidelity="fast", params={"radius_m": 100.0}),
    )

    assert response["current"]["ay_max_g"] == corner["result"]["ay_max_g"]
    assert corner["cached"] is True


def test_one_car_is_estimated_from_three_runs(client, db_path):
    estimate(client)

    assert count_runs(db_path) == 3


def test_the_corner_does_not_depend_on_the_track(client):
    composite = estimate(client, track_slug="composite")
    twisty = estimate(client, track_slug="twisty")

    assert composite["current"]["ay_max_g"] == twisty["current"]["ay_max_g"]


@pytest.mark.parametrize("degrees", [2.0, 5.0, 10.0])
def test_more_wing_gains_cornering_and_costs_top_speed(client, degrees):
    response = estimate(client, more_wing(degrees))

    assert response["delta"]["ay_max_g"] > 0
    assert response["main_cost"] == "v_max_mps"


def test_removing_wing_costs_cornering(client):
    response = estimate(client, example_car(), base=wings(35.0))

    assert response["delta"]["ay_max_g"] < 0
    assert response["main_cost"] == "ay_max_g"
