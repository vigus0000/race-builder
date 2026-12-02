"""Error responses: docs/contract.md section 9.2, one or more cases per code."""

import json
import math

import pytest

from contract_helpers import (
    api_client,
    assert_error,
    example_car,
    with_values,
)

CAR_ENDPOINTS = [
    ("GET", "/api/cars", None),
    ("POST", "/api/cars", {"name": "first"}),
    ("GET", "/api/cars/1/versions", None),
    ("POST", "/api/cars/1/versions", "EXAMPLE"),
]


def new_player(client, name: str = "alice") -> dict:
    response = client.post("/api/players", json={"name": name})
    assert response.status_code == 201, response.text
    return {"X-Player-Id": str(response.json()["id"])}


def new_car(client, headers: dict) -> int:
    response = client.post("/api/cars", json={"name": "first"}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.mark.parametrize(
    "changes, path",
    [
        ({"power_unit.cylinders": 1}, "power_unit.cylinders"),
        ({"power_unit.gear_ratios.0": 31.0}, "power_unit.gear_ratios[0]"),
        (
            {"power_unit.aspiration": "na", "power_unit.boost_ratio": 2.0},
            "power_unit.boost_ratio",
        ),
        ({"power_unit.gear_ratios.2": 9.2}, "power_unit.gear_ratios[2]"),
        ({"power_unit.ers_capacity_J": 0.0}, "power_unit.ers_power_W"),
        ({"aero.ride_height_rear_m": 0.19}, "aero.ride_height_rear_m"),
        (
            {"chassis.wheelbase_m": 2.0, "chassis.track_front_m": 2.1},
            "chassis.track_front_m",
        ),
        ({"chassis.wheelbase_m": 2.2, "chassis.track_rear_m": 2.3}, "chassis.track_rear_m"),
        ({"unlocks": ["fan_car"]}, "unlocks"),
    ],
    ids=["range", "list-item", "C1", "C2", "C3", "C4", "C5-front", "C5-rear", "C6"],
)
def test_invalid_spec_reports_the_field(tmp_path, changes, path):
    with api_client(tmp_path / "test.db") as client:
        alice = new_player(client)
        url = f"/api/cars/{new_car(client, alice)}/versions"

        response = client.post(
            url, json=with_values(example_car(), changes), headers=alice
        )
        stored = client.get(url, headers=alice).json()

    details = assert_error(response, 422, "validation_error")
    assert details[0]["path"] == path
    assert stored == []


def test_unknown_field_is_a_validation_error(tmp_path):
    data = example_car()
    data["aero"]["front_wing"]["color"] = "red"
    with api_client(tmp_path / "test.db") as client:
        alice = new_player(client)
        url = f"/api/cars/{new_car(client, alice)}/versions"

        response = client.post(url, json=data, headers=alice)

    details = assert_error(response, 422, "validation_error")
    assert [d["path"] for d in details] == ["aero.front_wing.color"]


@pytest.mark.parametrize(
    "body",
    [
        json.dumps(with_values(example_car(), {"weight.ballast_mass_kg": math.nan})),
        json.dumps(with_values(example_car(), {"weight.ballast_mass_kg": math.inf})),
        '{"schema_version": 1,',
    ],
    ids=["nan", "infinity", "malformed"],
)
def test_bad_json_values_are_validation_errors(tmp_path, body):
    with api_client(tmp_path / "test.db") as client:
        alice = new_player(client)
        url = f"/api/cars/{new_car(client, alice)}/versions"

        response = client.post(
            url, content=body, headers={**alice, "Content-Type": "application/json"}
        )

    assert_error(response, 422, "validation_error")


@pytest.mark.parametrize(
    "url, body",
    [
        ("/api/players", {}),
        ("/api/players", {"name": ""}),
        ("/api/players", {"name": "   "}),
        ("/api/players", {"name": "x" * 41}),
        ("/api/players", {"name": "alice", "admin": True}),
        ("/api/cars", {"name": ""}),
        ("/api/cars", {"name": "x" * 41}),
        ("/api/cars", {"name": "a", "player_id": 1}),
    ],
)
def test_invalid_names_and_extra_fields(tmp_path, url, body):
    with api_client(tmp_path / "test.db") as client:
        alice = new_player(client, "someone")

        response = client.post(url, json=body, headers=alice)

    assert_error(response, 422, "validation_error")


@pytest.mark.parametrize("method, url, body", CAR_ENDPOINTS)
@pytest.mark.parametrize(
    "headers",
    [{}, {"X-Player-Id": "abc"}, {"X-Player-Id": "999"}],
    ids=["missing", "not-a-number", "unknown-player"],
)
def test_car_endpoints_need_a_known_player(tmp_path, method, url, body, headers):
    if body == "EXAMPLE":
        body = example_car()
    with api_client(tmp_path / "test.db") as client:
        new_car(client, new_player(client))

        response = client.request(method, url, json=body, headers=headers)

    assert_error(response, 400, "bad_request")


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_unknown_car_is_not_found(tmp_path, method):
    body = example_car() if method == "POST" else None
    with api_client(tmp_path / "test.db") as client:
        alice = new_player(client)

        response = client.request(
            method, "/api/cars/999/versions", json=body, headers=alice
        )

    assert_error(response, 404, "not_found")


def test_unknown_route_uses_the_same_error_shape(tmp_path):
    with api_client(tmp_path / "test.db") as client:
        response = client.get("/api/nothing-here")

    assert_error(response, 404, "not_found")


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_another_players_car_is_forbidden(tmp_path, method):
    body = example_car() if method == "POST" else None
    with api_client(tmp_path / "test.db") as client:
        alice = new_player(client, "alice")
        bob = new_player(client, "bob")
        url = f"/api/cars/{new_car(client, alice)}/versions"

        response = client.request(method, url, json=body, headers=bob)
        stored = client.get(url, headers=alice).json()

    assert_error(response, 403, "forbidden")
    assert stored == []


def test_duplicate_player_name_is_a_conflict(tmp_path):
    with api_client(tmp_path / "test.db") as client:
        new_player(client, "alice")

        response = client.post("/api/players", json={"name": "alice"})

    assert_error(response, 409, "conflict")


def test_unexpected_failure_does_not_leak_details(tmp_path, monkeypatch):
    def explode(*args, **kwargs):
        raise RuntimeError("secret internal detail")

    with api_client(tmp_path / "test.db", raise_server_exceptions=False) as client:
        from app.db.repositories import parts_catalog

        monkeypatch.setattr(parts_catalog, "list_all", explode)

        response = client.get("/api/parts")

    assert_error(response, 500, "internal_error")
    assert "secret internal detail" not in response.text
