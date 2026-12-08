"""The reliability fields of a lap result (docs/contract.md section 5.4)."""

import json

import pytest

from contract_helpers import (
    api_client,
    assert_result_rejected,
    file_db,
    load_fixture,
    validate_result,
    with_values,
    without,
)
from s3_helpers import body, simulate

PARTS = ["engine_thermal", "engine_mechanical", "tyre_front", "tyre_rear"]
LIVES = ["tyre_life_front_m", "tyre_life_rear_m"]


def lap_result() -> dict:
    return load_fixture("results/lap.json")


def test_a_lap_names_the_reliability_of_each_part():
    parts = validate_result(lap_result()).reliability_parts

    assert [name for name in type(parts).model_fields] == PARTS


@pytest.mark.parametrize("name", PARTS)
@pytest.mark.parametrize("value", [-0.1, 1.1])
def test_a_part_reliability_is_a_fraction(name, value):
    assert_result_rejected(
        with_values(lap_result(), {f"reliability_parts.{name}": value})
    )


@pytest.mark.parametrize("name", PARTS)
def test_every_part_is_required(name):
    assert_result_rejected(without(lap_result(), f"reliability_parts.{name}"))


@pytest.mark.parametrize("name", LIVES)
def test_a_tyre_life_is_positive_or_unknown(name):
    validate_result(with_values(lap_result(), {name: None}))
    assert_result_rejected(with_values(lap_result(), {name: 0.0}))
    assert_result_rejected(without(lap_result(), name))


@pytest.mark.parametrize("stops", [0, 4, 1.5])
def test_there_are_one_to_three_pit_stops(stops):
    assert_result_rejected(with_values(lap_result(), {"pit_stops": stops}))
    assert_result_rejected(without(lap_result(), "pit_stops"))


def test_a_run_stored_in_an_older_form_is_not_found(tmp_path):
    db_path = tmp_path / "app.db"
    with api_client(db_path) as client:
        run_id = simulate(client, body("lap"))["run_id"]
        with file_db(db_path) as conn:
            (stored,) = conn.execute(
                "SELECT result_json FROM runs WHERE id = ?", (run_id,)
            ).fetchone()
            old = json.loads(stored)
            del old["reliability_parts"]
            conn.execute(
                "UPDATE runs SET result_json = ? WHERE id = ?",
                (json.dumps(old), run_id),
            )
            conn.commit()

        response = client.get(f"/api/runs/{run_id}")

    assert response.status_code == 404, response.text
    assert response.json()["error"]["code"] == "not_found"
