"""GET /api/tracks, /api/tracks/{slug} and /api/runs/{id} (docs/decisions/0006)."""

import pytest

from contract_helpers import api_client, assert_error
from s3_helpers import RESERVED_TRACK, SEEDS, body, ok, simulate, track_file


@pytest.fixture
def client(tmp_path):
    with api_client(tmp_path / "app.db") as client:
        yield client


def test_the_track_list_shows_the_three_seeds(client):
    tracks = ok(client.get("/api/tracks"))

    assert {t["slug"]: t["downforce_class"] for t in tracks} == SEEDS
    assert len(tracks) == len(SEEDS)


def test_a_track_summary_has_no_sample_arrays(client):
    by_slug = {t["slug"]: t for t in ok(client.get("/api/tracks"))}
    data = track_file("composite")

    assert set(by_slug["composite"]) == {
        "slug",
        "name",
        "source",
        "downforce_class",
        "closed",
        "length_m",
    }
    assert by_slug["composite"]["length_m"] == len(data["x_m"]) * data["ds_m"]


@pytest.mark.parametrize("slug", SEEDS)
def test_a_track_is_returned_in_full(client, slug):
    from app.schemas import Track

    served = ok(client.get(f"/api/tracks/{slug}"))

    assert Track.model_validate(served) == Track.model_validate(track_file(slug))


@pytest.mark.parametrize("slug", ["nowhere", RESERVED_TRACK])
def test_unknown_and_reserved_tracks_are_not_found(client, slug):
    ok(client.get("/api/tracks/composite"))

    assert_error(client.get(f"/api/tracks/{slug}"), 404, "not_found")


@pytest.mark.parametrize("test_type", ["wind", "corner", "lap"])
def test_a_run_can_be_read_back(client, test_type):
    response = simulate(client, body(test_type))

    record = ok(client.get(f"/api/runs/{response['run_id']}"))

    assert record == {"run_id": response["run_id"], "result": response["result"]}


def test_a_missing_run_is_not_found(client):
    run_id = simulate(client, body("wind"))["run_id"]
    ok(client.get(f"/api/runs/{run_id}"))

    assert_error(client.get(f"/api/runs/{run_id + 1}"), 404, "not_found")


@pytest.mark.parametrize("run_id", ["abc", "0", str(2**63)])
def test_a_malformed_run_id_is_rejected(client, run_id):
    assert_error(client.get(f"/api/runs/{run_id}"), 422, "validation_error")
