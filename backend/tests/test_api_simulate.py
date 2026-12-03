"""POST /api/simulate (docs/contract.md sections 5.1 and 9.1)."""

import pytest

from contract_helpers import api_client, assert_error, example_car, with_values
from s3_helpers import body, direct, saved_version, simulate, track_file


@pytest.fixture
def client(tmp_path):
    with api_client(tmp_path / "app.db") as client:
        yield client


def test_response_is_the_contract_envelope(client):
    response = simulate(client, body("wind"))

    assert set(response) == {"run_id", "cached", "elapsed_ms", "result"}
    assert isinstance(response["run_id"], int)
    assert response["cached"] is False
    assert response["elapsed_ms"] >= 0


# Each test type gives exactly what the physics core gives.


@pytest.mark.parametrize("test_type", ["wind", "straight", "corner"])
def test_the_result_comes_straight_from_the_physics_core(client, test_type):
    from app.sim import CornerTest, StraightTest, WindTest

    test = {"wind": WindTest, "straight": StraightTest, "corner": CornerTest}

    response = simulate(client, body(test_type))

    assert response["result"] == direct(example_car(), test[test_type]())


@pytest.mark.parametrize("fidelity", ["full", "fast"])
def test_a_lap_comes_straight_from_the_physics_core(client, fidelity):
    from app.schemas import Track
    from app.sim import LapTest

    track = Track.model_validate(track_file("composite"))

    response = simulate(client, body("lap", fidelity=fidelity))

    assert response["result"] == direct(example_car(), LapTest(track), fidelity)
    assert response["result"]["track_slug"] == "composite"


def test_wind_returns_downforce_and_drag_curves(client):
    result = simulate(client, body("wind"))["result"]

    assert result["speed_mps"] == [float(v) for v in range(20, 101, 10)]
    assert result["downforce_N"] == sorted(result["downforce_N"])
    assert result["drag_N"] == sorted(result["drag_N"])
    assert len(result["downforce_N"]) == len(result["speed_mps"])


def test_wind_speeds_can_be_chosen(client):
    result = simulate(client, body("wind", params={"speeds_mps": [30.0, 90.0]}))

    assert result["result"]["speed_mps"] == [30.0, 90.0]


def test_straight_defaults_to_0_to_300_kph(client):
    result = simulate(client, body("straight"))["result"]

    assert result["mode"] == "accel"
    assert result["samples"]["v_mps"][0] == 0.0
    assert result["v_end_mps"] == pytest.approx(83.333)
    assert result["duration_s"] > 0
    assert result["distance_m"] > 0


def test_braking_defaults_to_300_to_0_kph(client):
    result = simulate(client, body("straight", params={"mode": "brake"}))["result"]

    assert result["mode"] == "brake"
    assert result["samples"]["v_mps"][0] == pytest.approx(83.333)
    assert result["v_end_mps"] == 0.0
    assert result["duration_s"] > 0
    assert result["distance_m"] > 0


def test_corner_reports_the_largest_lateral_g(client):
    default = simulate(client, body("corner"))["result"]
    wide = simulate(client, body("corner", params={"radius_m": 250.0}))["result"]

    assert default["radius_m"] == 100.0
    assert wide["radius_m"] == 250.0
    assert default["ay_max_g"] > 0
    assert wide["v_max_mps"] > default["v_max_mps"]


def test_fuel_mode_defaults_to_a_race_distance(client):
    race = simulate(client, body("wind"))["result"]["summary"]
    final = simulate(client, body("wind", fuel_mode="final_lap"))["result"]["summary"]

    assert race["fuel_mass_kg"] > final["fuel_mass_kg"] > 0


def test_null_track_and_params_are_accepted(client):
    simulate(client, body("corner", track_slug=None, params=None))


# Cars referenced by version


def test_a_stored_version_can_be_simulated(client):
    headers, version = saved_version(client, "driver")

    response = simulate(
        client, body("wind", car={"car_version_id": version["id"]}), headers=headers
    )

    assert response["result"]["spec_hash"] == version["spec_hash"]


def test_a_version_reference_needs_a_player(client):
    _, version = saved_version(client, "driver")

    response = client.post(
        "/api/simulate", json=body("wind", car={"car_version_id": version["id"]})
    )

    assert_error(response, 400, "bad_request")


def test_another_players_version_is_forbidden(client):
    _, version = saved_version(client, "owner")
    headers, _ = saved_version(client, "stranger")

    response = client.post(
        "/api/simulate",
        json=body("wind", car={"car_version_id": version["id"]}),
        headers=headers,
    )

    assert_error(response, 403, "forbidden")


def test_a_missing_version_is_not_found(client):
    headers, version = saved_version(client, "driver")
    simulate(
        client, body("wind", car={"car_version_id": version["id"]}), headers=headers
    )

    response = client.post(
        "/api/simulate",
        json=body("wind", car={"car_version_id": 999999}),
        headers=headers,
    )

    assert_error(response, 404, "not_found")


# Errors


def test_an_unknown_track_is_not_found(client):
    simulate(client, body("lap"))

    response = client.post("/api/simulate", json=body("lap", track_slug="nowhere"))

    assert_error(response, 404, "not_found")


def rejected(client, request: dict) -> set[str]:
    response = client.post("/api/simulate", json=request)
    return {detail["path"] for detail in assert_error(response, 422, "validation_error")}


def test_an_invalid_car_is_rejected_at_its_field(client):
    car = with_values(example_car(), {"power_unit.aspiration": "na"})

    assert "car.power_unit.boost_ratio" in rejected(client, body("wind", car=car))


@pytest.mark.parametrize(
    "request_body, path",
    [
        (body("lap", track_slug=None), "track_slug"),
        (body("wind", track_slug="composite"), "track_slug"),
        (body("lap", params={"radius_m": 100.0}), "params"),
        (body("wind", params={"speeds_mps": [4.0]}), "params.speeds_mps[0]"),
        (body("wind", params={"speeds_mps": [30.0, 30.0]}), "params.speeds_mps"),
        (body("wind", params={"speeds_mps": []}), "params.speeds_mps"),
        (
            body("wind", params={"speeds_mps": [float(v) for v in range(5, 66)]}),
            "params.speeds_mps",
        ),
        (body("corner", params={"radius_m": 9.0}), "params.radius_m"),
        (body("corner", params={"radius_m": 1001.0}), "params.radius_m"),
        (body("corner", params={"speeds_mps": [30.0]}), "params.speeds_mps"),
        (body("straight", params={"mode": "drift"}), "params.mode"),
        (body("straight", params={"v_start_mps": 151.0}), "params.v_start_mps"),
        (body("straight", params={"v_start_mps": 100.0}), "params.v_end_mps"),
        (
            body("straight", params={"mode": "brake", "v_end_mps": 90.0}),
            "params.v_end_mps",
        ),
        (body("wind", fidelity="rough"), "fidelity"),
        (body("drag"), "test_type"),
        (body("wind", fuel_mode="empty"), "fuel_mode"),
        (body("wind", extra=1), "extra"),
    ],
)
def test_requests_that_break_the_rules_are_rejected(client, request_body, path):
    assert path in rejected(client, request_body)


@pytest.mark.parametrize("name", ["car", "test_type", "fidelity"])
def test_required_fields(client, name):
    request = body("wind")
    del request[name]

    assert name in rejected(client, request)
