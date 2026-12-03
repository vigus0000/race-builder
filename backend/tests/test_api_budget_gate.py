"""A car over budget cannot be tested (docs/decisions/0008 section 11).

The same holds for a part the catalog does not sell.
"""

import pytest

from contract_helpers import api_client, assert_error, example_car, file_db, with_values
from s3_helpers import body, count_runs, saved_version

TOO_DEAR = 1_000_000


def soft_car() -> dict:
    return with_values(example_car(), {"tires.compound": "soft"})


def edit_catalog(db_path, sql: str) -> None:
    with file_db(db_path) as conn:
        assert conn.execute(sql).rowcount > 0, sql


def price_soft_tyres_out(db_path) -> None:
    """The soft car goes over budget; the example car does not."""
    edit_catalog(
        db_path,
        f"UPDATE parts_catalog SET cost = {TOO_DEAR} WHERE key = 'tires.compound=soft'",
    )


def estimate(client, car: dict, **fields):
    request = {"car": car, "track_slug": "composite"} | fields
    headers = request.pop("headers", None)
    return client.post("/api/estimate", json=request, headers=headers)


def paths(response) -> list[str]:
    return [d["path"] for d in assert_error(response, 422, "validation_error")]


@pytest.mark.parametrize("test_type", ["wind", "straight", "corner", "lap"])
def test_a_car_over_budget_cannot_be_simulated(tmp_path, test_type):
    db_path = tmp_path / "app.db"
    with api_client(db_path) as client:
        price_soft_tyres_out(db_path)

        response = client.post("/api/simulate", json=body(test_type, car=soft_car()))

    assert paths(response) == ["car.budget"]
    assert count_runs(db_path) == 0


def test_a_part_that_is_not_sold_cannot_be_simulated(tmp_path):
    db_path = tmp_path / "app.db"
    with api_client(db_path) as client:
        edit_catalog(db_path, "DELETE FROM parts_catalog WHERE key = 'tires.compound=soft'")

        response = client.post("/api/simulate", json=body(car=soft_car()))

    assert paths(response) == ["car.tires.compound"]


def test_a_saved_version_over_budget_cannot_be_simulated(tmp_path):
    db_path = tmp_path / "app.db"
    with api_client(db_path) as client:
        headers, version = saved_version(client, "driver", soft_car())
        price_soft_tyres_out(db_path)

        response = client.post(
            "/api/simulate",
            json=body(car={"car_version_id": version["id"]}),
            headers=headers,
        )

    assert paths(response) == ["car.budget"]


def test_a_cached_result_is_not_handed_out_once_over_budget(tmp_path):
    db_path = tmp_path / "app.db"
    with api_client(db_path) as client:
        first = client.post("/api/simulate", json=body(car=soft_car()))
        assert first.status_code == 200, first.text
        price_soft_tyres_out(db_path)

        response = client.post("/api/simulate", json=body(car=soft_car()))

    assert paths(response) == ["car.budget"]


def test_a_car_over_budget_cannot_be_estimated(tmp_path):
    db_path = tmp_path / "app.db"
    with api_client(db_path) as client:
        price_soft_tyres_out(db_path)

        response = estimate(client, soft_car())

    assert paths(response) == ["car.budget"]
    assert count_runs(db_path) == 0


@pytest.mark.parametrize(
    "car, expected",
    [(example_car(), ["base.budget"]), (soft_car(), ["car.budget", "base.budget"])],
    ids=["base-only", "both"],
)
def test_a_base_given_in_full_must_fit_the_budget_too(tmp_path, car, expected):
    db_path = tmp_path / "app.db"
    with api_client(db_path) as client:
        price_soft_tyres_out(db_path)

        response = estimate(client, car, base=soft_car())

    assert paths(response) == expected


def test_a_saved_base_is_only_a_reference(tmp_path):
    db_path = tmp_path / "app.db"
    with api_client(db_path) as client:
        headers, version = saved_version(client, "driver", soft_car())
        price_soft_tyres_out(db_path)

        response = estimate(
            client,
            example_car(),
            base={"car_version_id": version["id"]},
            headers=headers,
        )

    assert response.status_code == 200, response.text


def test_contract_rules_come_before_the_budget_when_testing(tmp_path):
    db_path = tmp_path / "app.db"
    with api_client(db_path) as client:
        edit_catalog(db_path, f"UPDATE parts_catalog SET cost = {TOO_DEAR} WHERE cost > 0")

        response = estimate(
            client, with_values(example_car(), {"power_unit.aspiration": "na"})
        )

    assert paths(response) == ["car.power_unit.boost_ratio"]


def test_a_car_within_budget_is_tested_as_before(tmp_path):
    db_path = tmp_path / "app.db"
    with api_client(db_path) as client:
        price_soft_tyres_out(db_path)

        response = client.post("/api/simulate", json=body())

    assert response.status_code == 200, response.text
