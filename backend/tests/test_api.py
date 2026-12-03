"""S1 endpoints: players, parts, cars and car versions."""

from contract_helpers import (
    api_client,
    example_car,
    file_db,
    validate_car,
    with_values,
)


def new_player(client, name: str = "alice") -> dict:
    response = client.post("/api/players", json={"name": name})
    assert response.status_code == 201, response.text
    return {"X-Player-Id": str(response.json()["id"])}


def new_car(client, headers: dict, name: str = "first") -> int:
    response = client.post("/api/cars", json={"name": name}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_create_player(tmp_path):
    with api_client(tmp_path / "test.db") as client:
        response = client.post("/api/players", json={"name": "alice"})

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id", "name"}
    assert isinstance(body["id"], int)
    assert body["name"] == "alice"


def test_parts_catalog_is_seeded_at_startup(tmp_path):
    with api_client(tmp_path / "test.db") as client:
        response = client.get("/api/parts")

    assert response.status_code == 200
    assert response.json() != []


def test_parts_catalog_lists_rows(tmp_path):
    db_path = tmp_path / "test.db"
    with api_client(db_path) as client:
        from app.db.repositories import parts_catalog

        with file_db(db_path) as conn:
            conn.execute("DELETE FROM parts_catalog")
            parts_catalog.create(conn, "tires.compound=soft", cost=5.0)

        response = client.get("/api/parts")

    assert response.json() == [
        {
            "key": "tires.compound=soft",
            "min_value": None,
            "max_value": None,
            "cost": 5.0,
        }
    ]


def test_create_and_list_own_cars(tmp_path):
    with api_client(tmp_path / "test.db") as client:
        alice = new_player(client, "alice")
        bob = new_player(client, "bob")
        first = new_car(client, alice, "first")
        new_car(client, bob, "other")

        response = client.get("/api/cars", headers=alice)

    assert response.status_code == 200
    assert response.json() == [{"id": first, "name": "first"}]


def test_create_and_list_versions(tmp_path):
    from app.schemas.hashing import spec_hash

    changed = with_values(
        example_car(),
        {"livery.primary_color": "#ABCDEF", "power_unit.max_rpm": 14000},
    )
    with api_client(tmp_path / "test.db") as client:
        alice = new_player(client)
        car_id = new_car(client, alice)
        url = f"/api/cars/{car_id}/versions"

        first = client.post(url, json=example_car(), headers=alice)
        second = client.post(url, json=changed, headers=alice)
        listed = client.get(url, headers=alice)

    assert first.status_code == 201, first.text
    body = first.json()
    assert set(body) == {"id", "car_id", "version", "spec_hash", "spec"}
    assert (body["car_id"], body["version"]) == (car_id, 1)
    assert body["spec"] == example_car()
    assert body["spec_hash"] == spec_hash(example_car())

    assert second.json()["version"] == 2
    assert second.json()["spec"] == validate_car(changed).model_dump(mode="json")
    assert second.json()["spec"]["livery"]["primary_color"] == "#abcdef"
    assert '"max_rpm":14000.0' in second.text

    assert listed.status_code == 200
    assert listed.json() == [first.json(), second.json()]


def test_data_survives_a_restart(tmp_path):
    db_path = tmp_path / "test.db"
    with api_client(db_path) as client:
        alice = new_player(client)
        car_id = new_car(client, alice)
        client.post(f"/api/cars/{car_id}/versions", json=example_car(), headers=alice)

    with api_client(db_path) as client:
        listed = client.get(f"/api/cars/{car_id}/versions", headers=alice)

    assert [v["version"] for v in listed.json()] == [1]
