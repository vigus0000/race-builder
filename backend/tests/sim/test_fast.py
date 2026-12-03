"""Fast fidelity: segments of at most about 25 m that follow the corners."""

import math
from functools import lru_cache

import pytest

from contract_helpers import circle_track
from s3_helpers import track_file
from sim_helpers import G, all_tests, car, project_calibration, stadium


def run(test, fidelity: str, level: str = "L2"):
    from app.sim import simulate

    return simulate(car(), project_calibration(), test, level=level, fidelity=fidelity)


def composite():
    from app.schemas import Track

    return Track.model_validate(track_file("composite"))


@lru_cache(maxsize=None)
def composite_lap(fidelity: str):
    from app.sim import LapTest

    return run(LapTest(composite()), fidelity)


def gaps(samples) -> list[float]:
    return [b - a for a, b in zip(samples.s_m, samples.s_m[1:])]


def curvatures(samples) -> list[float]:
    """Curvature of each segment, recovered from the lateral acceleration."""
    return [ay * G / v**2 for ay, v in zip(samples.ay_g[:-1], samples.v_mps[:-1])]


def test_a_fast_lap_is_labelled_fast():
    fast, full = composite_lap("fast"), composite_lap("full")

    assert fast.fidelity == "fast"
    assert full.fidelity == "full"
    assert fast.model_version == full.model_version
    assert fast.spec_hash == full.spec_hash


def test_a_fast_lap_is_sampled_about_every_25_m():
    samples = composite_lap("fast").samples
    steps = gaps(samples)
    length = len(composite().x_m) * composite().ds_m

    assert samples.s_m[0] == 0
    assert samples.s_m[-1] == pytest.approx(length, rel=1e-9)
    assert max(steps) <= 25.5
    assert sum(steps) / len(steps) >= 15


def test_a_fast_lap_keeps_the_corners():
    samples = composite_lap("fast").samples
    kappa = curvatures(samples)

    turned = sum(k * step for k, step in zip(kappa, gaps(samples)))
    tightest = max(abs(k) for k in composite().curvature_1pm)

    assert turned == pytest.approx(2 * math.pi, abs=0.05)
    assert max(abs(k) for k in kappa) == pytest.approx(tightest, rel=0.02)


def test_a_fast_lap_is_close_to_the_full_lap():
    fast, full = composite_lap("fast"), composite_lap("full")

    assert fast.lap_time_s == pytest.approx(full.lap_time_s, rel=0.02)
    assert fast.v_max_mps == pytest.approx(full.v_max_mps, rel=0.02)


def test_a_fast_lap_is_repeatable():
    from app.sim import LapTest

    again = run(LapTest(composite()), "fast")

    assert again.model_dump_json() == composite_lap("fast").model_dump_json()


@pytest.mark.parametrize("level", ["L1", "L2"])
@pytest.mark.parametrize("name", ["circle", "stadium"])
def test_short_tracks_have_fast_laps(level, name):
    from app.schemas import Track
    from app.sim import LapTest

    track = stadium() if name == "stadium" else Track.model_validate(circle_track())

    fast = run(LapTest(track), "fast", level)
    full = run(LapTest(track), "full", level)

    assert fast.lap_time_s == pytest.approx(full.lap_time_s, rel=0.02)
    assert max(gaps(fast.samples)) <= 25.5


@pytest.mark.parametrize("name", ["wind", "straight", "corner"])
def test_tests_without_a_track_are_the_same_at_both_fidelities(name):
    test = all_tests()[name]

    fast = run(test, "fast").model_dump(mode="json")
    full = run(test, "full").model_dump(mode="json")

    assert fast.pop("fidelity") == "fast"
    assert full.pop("fidelity") == "full"
    assert fast == full


def test_unknown_fidelity_is_rejected():
    with pytest.raises(ValueError):
        run(all_tests()["wind"], "rough")


@pytest.mark.parametrize("level", ["L1", "L2"])
def test_the_model_version_is_known_without_simulating(level):
    from app.sim import model_version

    result = run(all_tests()["wind"], "full", level)

    assert model_version(project_calibration(), level) == result.model_version
