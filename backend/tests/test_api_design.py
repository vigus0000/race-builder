"""The design endpoint and the budget check when saving (docs/decisions/0008)."""

import pytest

from contract_helpers import (
    CAR_FIXTURES,
    api_client,
    assert_error,
    example_car,
    file_db,
    load_fixture,
    with_values,
)


def new_versions_url(client, name: str = "alice") -> tuple[str, dict]:
    player = client.post("/api/players", json={"name": name}).json()
    headers = {"X-Player-Id": str(player["id"])}
    car = client.post("/api/cars", json={"name": "car"}, headers=headers).json()
    return f"/api/cars/{car['id']}/versions", headers


def save(client, car: dict) -> tuple:
    """Try to store a car: (response, versions stored afterwards)."""
    url, headers = new_versions_url(client)
    response = client.post(url, json=car, headers=headers)
    return response, client.get(url, headers=headers).json()


def edit_catalog(db_path, sql: str) -> None:
    with file_db(db_path) as conn:
        assert conn.execute(sql).rowcount > 0, sql


def most_expensive_car(parts: list[dict]) -> dict:
    """Every range at its maximum and every field at its dearest option."""
    changes = {}
    dearest: dict[str, tuple[float, str]] = {}
    for row in parts:
        path, _, value = row["key"].partition("=")
        if value:
            if path not in dearest or row["cost"] > dearest[path][0]:
                dearest[path] = (row["cost"], value)
        elif row["max_value"] is not None and row["cost"] > 0:
            changes[path] = row["max_value"]
    for path, (_, value) in dearest.items():
        changes[path] = int(value) if value.isdigit() else value
    if "livery.number" in changes:
        changes["livery.number"] = int(changes["livery.number"])
    return with_values(example_car(), changes)


def test_the_design_setup_has_a_budget_and_the_example_car(tmp_path):
    with api_client(tmp_path / "app.db") as client:
        response = client.get("/api/design")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"budget_limit", "default_car"}
    assert body["budget_limit"] > 0
    assert body["default_car"] == example_car()


@pytest.mark.parametrize("fixture", CAR_FIXTURES)
def test_the_fixture_cars_fit_the_budget(tmp_path, fixture):
    with api_client(tmp_path / "app.db") as client:
        parts = client.get("/api/parts").json()
        response, stored = save(client, load_fixture(fixture))

    assert parts != []
    assert response.status_code == 201, response.text
    assert len(stored) == 1


def test_buying_the_best_of_everything_is_over_budget(tmp_path):
    with api_client(tmp_path / "app.db") as client:
        car = most_expensive_car(client.get("/api/parts").json())
        response, stored = save(client, car)

    details = assert_error(response, 422, "validation_error")
    assert [d["path"] for d in details] == ["budget"]
    assert stored == []


def test_the_budget_follows_the_catalog_in_the_database(tmp_path):
    db_path = tmp_path / "app.db"
    with api_client(db_path) as client:
        edit_catalog(
            db_path,
            "UPDATE parts_catalog SET cost = 1000000 WHERE key = 'tires.compound=medium'",
        )
        response, stored = save(client, example_car())

    details = assert_error(response, 422, "validation_error")
    assert [d["path"] for d in details] == ["budget"]
    assert stored == []


@pytest.mark.parametrize(
    "sql, path",
    [
        (
            "UPDATE parts_catalog SET max_value = 10000 WHERE key = 'power_unit.max_rpm'",
            "power_unit.max_rpm",
        ),
        ("DELETE FROM parts_catalog WHERE key = 'tires.compound=medium'", "tires.compound"),
    ],
    ids=["outside-the-range", "option-not-sold"],
)
def test_a_part_that_is_not_sold_cannot_be_saved(tmp_path, sql, path):
    db_path = tmp_path / "app.db"
    with api_client(db_path) as client:
        edit_catalog(db_path, sql)
        response, stored = save(client, example_car())

    details = assert_error(response, 422, "validation_error")
    assert [d["path"] for d in details] == [path]
    assert stored == []


def test_contract_rules_are_reported_before_the_budget(tmp_path):
    db_path = tmp_path / "app.db"
    with api_client(db_path) as client:
        edit_catalog(db_path, "UPDATE parts_catalog SET cost = 1000000 WHERE cost > 0")
        response, _ = save(
            client, with_values(example_car(), {"power_unit.aspiration": "na"})
        )

    details = assert_error(response, 422, "validation_error")
    assert [d["path"] for d in details] == ["power_unit.boost_ratio"]


def test_another_player_learns_nothing_about_the_budget(tmp_path):
    db_path = tmp_path / "app.db"
    with api_client(db_path) as client:
        url, _ = new_versions_url(client, "owner")
        _, stranger = new_versions_url(client, "stranger")
        edit_catalog(db_path, "UPDATE parts_catalog SET cost = 1000000 WHERE cost > 0")

        response = client.post(url, json=example_car(), headers=stranger)

    assert_error(response, 403, "forbidden")
