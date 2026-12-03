"""The run cache (docs/contract.md section 7 and docs/decisions/0006 section 5)."""

import json

import pytest

from contract_helpers import api_client, example_car, file_db, with_values
from s3_helpers import body, count_runs, repainted, simulate


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "app.db"


@pytest.fixture
def client(db_path):
    with api_client(db_path) as client:
        yield client


def test_the_same_request_is_answered_from_the_cache(client, db_path):
    first = simulate(client, body("lap"))
    second = simulate(client, body("lap"))

    assert (first["cached"], second["cached"]) == (False, True)
    assert second["run_id"] == first["run_id"]
    assert second["result"] == first["result"]
    assert count_runs(db_path) == 1


def test_a_cache_hit_does_not_compute_again(client, db_path):
    run_id = simulate(client, body("corner"))["run_id"]
    with file_db(db_path) as conn:
        text = conn.execute(
            "SELECT result_json FROM runs WHERE id = ?", (run_id,)
        ).fetchone()[0]
        altered = json.loads(text)
        altered["v_max_mps"] = 1234.5
        conn.execute(
            "UPDATE runs SET result_json = ? WHERE id = ?",
            (json.dumps(altered), run_id),
        )

    assert simulate(client, body("corner"))["result"]["v_max_mps"] == 1234.5


def test_a_new_paint_job_reuses_the_run(client, db_path):
    from app.schemas.hashing import spec_hash

    car = repainted(example_car())
    first = simulate(client, body("lap"))
    second = simulate(client, body("lap", car=car))

    assert second["cached"] is True
    assert second["run_id"] == first["run_id"]
    assert second["result"]["spec_hash"] == spec_hash(car)
    assert second["result"]["spec_hash"] != first["result"]["spec_hash"]
    assert count_runs(db_path) == 1


@pytest.mark.parametrize(
    "first, second",
    [
        (body("wind"), body("straight")),
        (body("wind"), body("wind", fidelity="fast")),
        (body("wind"), body("wind", fuel_mode="final_lap")),
        (body("wind"), body("wind", params={"speeds_mps": [40.0]})),
        (body("corner"), body("corner", params={"radius_m": 101.0})),
        (body("straight"), body("straight", params={"mode": "brake"})),
        (body("lap"), body("lap", track_slug="twisty")),
        (
            body("wind"),
            body(
                "wind",
                car=with_values(example_car(), {"aero.rear_wing.angle_deg": 16.0}),
            ),
        ),
    ],
    ids=[
        "test type",
        "fidelity",
        "fuel mode",
        "wind speeds",
        "radius",
        "straight mode",
        "track",
        "car",
    ],
)
def test_anything_that_changes_the_result_is_part_of_the_key(
    client, db_path, first, second
):
    one = simulate(client, first)
    two = simulate(client, second)

    assert two["cached"] is False
    assert two["run_id"] != one["run_id"]
    assert count_runs(db_path) == 2


@pytest.mark.parametrize(
    "test_type, written_out",
    [
        ("wind", {"speeds_mps": [float(v) for v in range(20, 101, 10)]}),
        ("straight", {"mode": "accel", "v_start_mps": 0.0, "v_end_mps": 83.333}),
        ("corner", {"radius_m": 100.0}),
    ],
)
def test_written_out_defaults_hit_the_same_run(client, test_type, written_out):
    one = simulate(client, body(test_type))
    two = simulate(client, body(test_type, params=written_out, fuel_mode="race"))

    assert two["cached"] is True
    assert two["run_id"] == one["run_id"]


def test_a_stored_version_and_its_spec_share_the_run(client):
    from s3_helpers import saved_version

    headers, version = saved_version(client, "driver")
    one = simulate(client, body("wind"))
    two = simulate(
        client, body("wind", car={"car_version_id": version["id"]}), headers=headers
    )

    assert two["run_id"] == one["run_id"]


def test_changed_calibration_computes_again(client, db_path):
    one = simulate(client, body("wind"))
    with file_db(db_path) as conn:
        conn.execute(
            "UPDATE calibration SET value = value * 1.01 "
            "WHERE key = 'environment.air_density_kgpm3'"
        )
        assert conn.total_changes == 1
    two = simulate(client, body("wind"))

    assert two["cached"] is False
    assert two["result"]["model_version"] != one["result"]["model_version"]
    assert two["result"]["downforce_N"] != one["result"]["downforce_N"]


def test_changed_track_data_computes_again(client, db_path):
    one = simulate(client, body("lap"))
    with file_db(db_path) as conn:
        text = conn.execute(
            "SELECT data_json FROM tracks WHERE slug = 'composite'"
        ).fetchone()[0]
        track = json.loads(text)
        track["friction_scale"] = [0.9] * len(track["friction_scale"])
        conn.execute(
            "UPDATE tracks SET data_json = ? WHERE slug = 'composite'",
            (json.dumps(track),),
        )
    two = simulate(client, body("lap"))

    assert two["cached"] is False
    assert two["result"]["lap_time_s"] > one["result"]["lap_time_s"]


def test_the_cache_survives_a_restart(db_path):
    with api_client(db_path) as client:
        one = simulate(client, body("wind"))
    with api_client(db_path) as client:
        two = simulate(client, body("wind"))

    assert two["cached"] is True
    assert two["run_id"] == one["run_id"]
