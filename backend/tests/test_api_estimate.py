"""POST /api/estimate (docs/contract.md section 6, docs/decisions/0006 section 8)."""

import pytest

from contract_helpers import api_client, assert_error, example_car, with_values
from s3_helpers import (
    SEEDS,
    body,
    calibration,
    ok,
    saved_version,
    simulate,
    track_file,
    wings,
)

METRICS = {
    "lap_time_s",
    "v_max_mps",
    "ay_max_g",
    "brake_dist_300_0_m",
    "tire_temp_max_C",
    "engine_temp_max_C",
    "reliability_index",
    "downforce_ref_N",
    "drag_ref_N",
    "total_mass_kg",
    "peak_power_W",
}

BIG_WINGS = wings(35.0)


@pytest.fixture
def client(tmp_path):
    with api_client(tmp_path / "app.db") as client:
        yield client


def estimate(client, car=None, track_slug="composite", **options) -> dict:
    headers = options.pop("headers", None)
    request = {"car": car or example_car(), "track_slug": track_slug, **options}
    return ok(client.post("/api/estimate", json=request, headers=headers))


def test_response_has_the_contract_fields(client):
    response = estimate(client, BIG_WINGS)

    assert set(response) == {
        "fidelity",
        "model_version",
        "current",
        "base",
        "delta",
        "uncertainty_pct",
        "main_cost",
    }
    assert response["fidelity"] == "fast"
    for name in ("current", "base", "delta"):
        assert set(response[name]) == METRICS
    assert 0 < response["uncertainty_pct"] <= 2.0


def test_metrics_are_read_from_the_two_results():
    from app.schemas import CarSpec, Track
    from app.services.estimate import metrics_from_results
    from app.sim import CornerTest, LapTest, StraightTest, simulate as run

    car = CarSpec.model_validate(example_car())
    track = Track.model_validate(track_file("composite"))
    lap = run(car, calibration(), LapTest(track))
    brake = run(car, calibration(), StraightTest(mode="brake"))
    corner = run(car, calibration(), CornerTest())

    metrics = metrics_from_results(lap, brake, corner).model_dump()

    assert metrics == {
        "lap_time_s": lap.lap_time_s,
        "v_max_mps": lap.v_max_mps,
        "ay_max_g": corner.ay_max_g,
        "brake_dist_300_0_m": brake.distance_m,
        "tire_temp_max_C": lap.tire_temp_max_C,
        "engine_temp_max_C": lap.engine_temp_max_C,
        "reliability_index": lap.reliability_index,
        "downforce_ref_N": lap.summary.downforce_ref_N,
        "drag_ref_N": lap.summary.drag_ref_N,
        "total_mass_kg": lap.summary.total_mass_kg,
        "peak_power_W": lap.summary.peak_power_W,
    }


def test_the_estimate_matches_fast_simulations(client):
    from app.schemas.result import CornerResult, LapResult, StraightResult
    from app.services.estimate import metrics_from_results

    response = estimate(client, BIG_WINGS)
    lap = simulate(client, body("lap", car=BIG_WINGS))
    brake = simulate(
        client,
        body("straight", car=BIG_WINGS, fidelity="fast", params={"mode": "brake"}),
    )
    corner = simulate(client, body("corner", car=BIG_WINGS, fidelity="fast"))

    measured = metrics_from_results(
        LapResult.model_validate(lap["result"]),
        StraightResult.model_validate(brake["result"]),
        CornerResult.model_validate(corner["result"]),
    )
    assert response["current"] == measured.model_dump()
    assert response["model_version"] == lap["result"]["model_version"]
    # The estimate went through the same cache.
    assert lap["cached"] is True
    assert brake["cached"] is True
    assert corner["cached"] is True


def test_delta_is_current_minus_base(client):
    response = estimate(client, BIG_WINGS)

    for name in METRICS:
        expected = response["current"][name] - response["base"][name]
        assert response["delta"][name] == expected


def test_the_example_car_is_the_default_base(client):
    omitted = estimate(client)
    explicit = estimate(client, base=None)

    assert omitted == explicit
    assert omitted["base"] == omitted["current"]
    assert set(omitted["delta"].values()) == {0.0}
    assert omitted["main_cost"] is None


def test_any_car_can_be_the_base(client):
    response = estimate(client, example_car(), base=BIG_WINGS)
    reverse = estimate(client, BIG_WINGS, base=example_car())

    assert response["base"] == reverse["current"]
    assert response["current"] == reverse["base"]


def test_a_stored_version_can_be_the_base(client):
    headers, version = saved_version(client, "driver", BIG_WINGS)

    response = estimate(client, base={"car_version_id": version["id"]}, headers=headers)

    assert response["base"] == estimate(client, BIG_WINGS)["current"]


def test_a_base_version_needs_a_player(client):
    _, version = saved_version(client, "driver")

    response = client.post(
        "/api/estimate",
        json={
            "car": example_car(),
            "base": {"car_version_id": version["id"]},
            "track_slug": "composite",
        },
    )

    assert_error(response, 400, "bad_request")


def test_more_wing_costs_top_speed(client):
    response = estimate(client, BIG_WINGS)

    assert response["delta"]["downforce_ref_N"] > 0
    assert response["delta"]["v_max_mps"] < 0
    assert response["main_cost"] == "v_max_mps"


def test_removing_wing_costs_cornering(client):
    response = estimate(client, example_car(), base=BIG_WINGS)

    assert response["delta"]["v_max_mps"] > 0
    assert response["delta"]["brake_dist_300_0_m"] > 0
    assert response["delta"]["ay_max_g"] < 0
    assert response["main_cost"] == "ay_max_g"


@pytest.mark.parametrize("slug", SEEDS)
def test_the_stated_uncertainty_covers_the_measured_gap(client, slug):
    from app.schemas import CarSpec, Track
    from app.sim import LapTest, simulate as run

    limit = estimate(client)["uncertainty_pct"]
    test = LapTest(Track.model_validate(track_file(slug)))

    for degrees in (4.0, 18.0, 35.0):
        car = CarSpec.model_validate(wings(degrees))
        full = run(car, calibration(), test).lap_time_s
        fast = run(car, calibration(), test, fidelity="fast").lap_time_s

        assert abs(fast - full) / full * 100 <= limit


def rejected(client, request: dict) -> set[str]:
    response = client.post("/api/estimate", json=request)
    return {detail["path"] for detail in assert_error(response, 422, "validation_error")}


@pytest.mark.parametrize(
    "request_body, path",
    [
        ({"car": example_car()}, "track_slug"),
        ({"track_slug": "composite"}, "car"),
        (
            {"car": example_car(), "track_slug": "composite", "base_spec": None},
            "base_spec",
        ),
        (
            {
                "car": with_values(example_car(), {"power_unit.aspiration": "na"}),
                "track_slug": "composite",
            },
            "car.power_unit.boost_ratio",
        ),
    ],
)
def test_requests_that_break_the_rules_are_rejected(client, request_body, path):
    assert path in rejected(client, request_body)


def test_an_unknown_track_is_not_found(client):
    estimate(client)

    response = client.post(
        "/api/estimate", json={"car": example_car(), "track_slug": "nowhere"}
    )

    assert_error(response, 404, "not_found")
