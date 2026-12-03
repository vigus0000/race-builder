"""Shared helpers for the physics tests.

Application modules are imported inside the helpers so that every test reports
its own result.
"""

import math
from functools import lru_cache

from hypothesis import settings

from contract_helpers import example_car, memory_db, with_values

G = 9.80665
LEVELS = ["L1", "L2"]

PROPERTY = settings(max_examples=10, deadline=None, derandomize=True, database=None)

MAX_COOLING = {"cooling.radiator_area_m2": 1.5, "cooling.inlet_area_m2": 0.15}

# A mildly tuned engine with generous cooling.
HEALTHY = {"power_unit.max_rpm": 12000.0, **MAX_COOLING}

# A large, boosted engine at extreme rpm with minimal cooling.
STRESSED = {
    "power_unit.cylinders": 6,
    "power_unit.displacement_m3": 0.012,
    "power_unit.boost_ratio": 4.0,
    "power_unit.max_rpm": 22000.0,
    "cooling.radiator_area_m2": 0.05,
    "cooling.inlet_area_m2": 0.005,
}


@lru_cache(maxsize=None)
def project_calibration():
    """The calibration shipped with the project, read through the database."""
    from app.db.calibration_seed import seed_calibration
    from app.db.repositories import calibration
    from app.sim import Calibration

    with memory_db() as conn:
        seed_calibration(conn)
        return Calibration.from_rows(calibration.list_all(conn))


def car(changes: dict | None = None):
    from app.schemas import CarSpec

    return CarSpec.model_validate(with_values(example_car(), changes or {}))


def run(spec, test, level: str = "L2", calibration=None):
    from app.sim import simulate

    return simulate(spec, calibration or project_calibration(), test, level=level)


def track_from_segments(segments: list[tuple[float, float]], ds: float):
    """A closed track made of (length_m, curvature_1pm) pieces, turning left.

    Every length must be a multiple of ds.
    """
    from app.schemas import Track

    xs, ys, curvature = [], [], []
    x = y = heading = 0.0
    for length, kappa in segments:
        count = round(length / ds)
        assert math.isclose(count * ds, length), "segment length must fit ds"
        for i in range(count + 1):
            s = i * ds
            if kappa == 0:
                px = x + s * math.cos(heading)
                py = y + s * math.sin(heading)
            else:
                px = x + (math.sin(heading + kappa * s) - math.sin(heading)) / kappa
                py = y - (math.cos(heading + kappa * s) - math.cos(heading)) / kappa
            if i < count:
                xs.append(px)
                ys.append(py)
                curvature.append(kappa)
        x, y, heading = px, py, heading + kappa * length
    n = len(xs)
    return Track.model_validate(
        {
            "schema_version": 1,
            "slug": "test-track",
            "name": "Test track",
            "source": "original",
            "downforce_class": "mid",
            "closed": True,
            "ds_m": ds,
            "x_m": xs,
            "y_m": ys,
            "curvature_1pm": curvature,
            "grade": [0.0] * n,
            "bank_rad": [0.0] * n,
            "friction_scale": [1.0] * n,
            "sectors": [
                {"name": "S1", "start_s_m": 0.0},
                {"name": "S2", "start_s_m": (n // 2) * ds},
            ],
        }
    )


def stadium(ds: float = 4.0):
    """Two 400 m straights and two 200 m half circles."""
    arc = (200.0, math.pi / 200.0)
    return track_from_segments([(400.0, 0.0), arc, (400.0, 0.0), arc], ds)


def rounded_rectangle(ds: float = 4.0):
    """Straights of 300 m and 200 m joined by 100 m quarter circles."""
    arc = (100.0, math.pi / 200.0)
    long, short = (300.0, 0.0), (200.0, 0.0)
    return track_from_segments([long, arc, short, arc, long, arc, short, arc], ds)


TRACKS = {"stadium": stadium, "rounded_rectangle": rounded_rectangle}


def length_m(track) -> float:
    return len(track.curvature_1pm) * track.ds_m


def warning_codes(result) -> set[str]:
    return {warning.code for warning in result.warnings}


def all_tests(fuel_mode: str = "race") -> dict:
    from app.sim import CornerTest, LapTest, StraightTest, WindTest

    return {
        "wind": WindTest(fuel_mode=fuel_mode),
        "straight": StraightTest(fuel_mode=fuel_mode),
        "corner": CornerTest(fuel_mode=fuel_mode),
        "lap": LapTest(stadium(), fuel_mode=fuel_mode),
    }


def top_speed(spec, level: str = "L2") -> float:
    from app.sim import StraightTest

    test = StraightTest(
        mode="accel", v_start_mps=0.0, v_end_mps=150.0, fuel_mode="final_lap"
    )
    return run(spec, test, level).v_end_mps


def corner_speed(spec, radius_m: float = 150.0, level: str = "L2") -> float:
    from app.sim import CornerTest

    return run(spec, CornerTest(radius_m=radius_m, fuel_mode="final_lap"), level).v_max_mps


def lap(spec, level: str = "L2", fuel_mode: str = "final_lap", **options):
    from app.sim import LapTest

    return run(spec, LapTest(stadium(), fuel_mode=fuel_mode), level, **options)
