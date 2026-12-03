"""The three seed circuits (docs/decisions/0006 section 4).

They are read through the API, so the tests cover what a player gets.
"""

import tempfile
from functools import lru_cache
from pathlib import Path

import pytest

from contract_helpers import api_client
from s3_helpers import SEEDS, calibration, ok, track_file, wings


@lru_cache(maxsize=None)
def served(slug: str) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        with api_client(Path(folder) / "seeds.db") as client:
            return ok(client.get(f"/api/tracks/{slug}"))


@lru_cache(maxsize=None)
def lap_time(slug: str, wing_deg: float) -> float:
    from app.schemas import CarSpec, Track
    from app.sim import LapTest, simulate

    track = Track.model_validate(served(slug))
    car = CarSpec.model_validate(wings(wing_deg))
    return simulate(car, calibration(), LapTest(track)).lap_time_s


@pytest.mark.parametrize("slug, downforce", SEEDS.items())
def test_seed_track_is_a_closed_original_circuit(slug, downforce):
    from app.schemas import Track

    track = Track.model_validate(served(slug))

    assert track.slug == slug
    assert track.downforce_class == downforce
    assert track.closed
    assert track.source == "original"
    assert 3000 <= track.length_m <= 7000
    assert track == Track.model_validate(track_file(slug))


def test_the_low_downforce_track_rewards_small_wings():
    assert lap_time("speedway", 4.0) < lap_time("speedway", 18.0)
    assert lap_time("speedway", 18.0) < lap_time("speedway", 35.0)


def test_the_high_downforce_track_rewards_large_wings():
    assert lap_time("twisty", 35.0) < lap_time("twisty", 18.0)
    assert lap_time("twisty", 18.0) < lap_time("twisty", 4.0)


def test_the_middle_track_rewards_medium_wings():
    assert lap_time("composite", 18.0) < lap_time("composite", 4.0)
    assert lap_time("composite", 18.0) < lap_time("composite", 35.0)
