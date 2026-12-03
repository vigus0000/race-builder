"""Shared helpers for the S3 tests (docs/decisions/0006).

Application modules are imported inside the helpers so that every test reports
its own result.
"""

import json
from functools import lru_cache

from contract_helpers import (
    FIXTURES,
    example_car,
    file_db,
    memory_db,
    with_values,
)

SEEDS = {"speedway": "low", "composite": "mid", "twisty": "high"}
RESERVED_TRACK = "__none__"


def body(test_type: str = "wind", **fields) -> dict:
    """A SimRequest. Laps default to the composite circuit at fast fidelity."""
    request = {"car": example_car(), "test_type": test_type, "fidelity": "full"}
    if test_type == "lap":
        request.update(fidelity="fast", track_slug="composite")
    request.update(fields)
    return request


def wings(deg: float) -> dict:
    return with_values(
        example_car(),
        {"aero.front_wing.angle_deg": deg, "aero.rear_wing.angle_deg": deg},
    )


def repainted(car: dict) -> dict:
    return with_values(
        car,
        {
            "livery.primary_color": "#00ff00",
            "livery.secondary_color": "#ffffff",
            "livery.pattern": "checker",
            "livery.number": 42,
        },
    )


def ok(response) -> dict:
    assert response.status_code == 200, response.text
    return response.json()


def simulate(client, request: dict, **options) -> dict:
    return ok(client.post("/api/simulate", json=request, **options))


@lru_cache(maxsize=None)
def calibration():
    from app.db.calibration_seed import seed_calibration
    from app.db.repositories import calibration as repository
    from app.sim import Calibration

    with memory_db() as conn:
        seed_calibration(conn)
        return Calibration.from_rows(repository.list_all(conn))


def track_file(slug: str) -> dict:
    path = FIXTURES / "tracks" / f"{slug}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def direct(car: dict, test, fidelity: str = "full") -> dict:
    """What the physics core itself returns, as the API would serialise it."""
    from app.schemas import CarSpec
    from app.sim import simulate as run

    spec = CarSpec.model_validate(car)
    return run(spec, calibration(), test, fidelity=fidelity).model_dump(mode="json")


def count_runs(db_path) -> int:
    with file_db(db_path) as conn:
        return conn.execute("SELECT count(*) FROM runs").fetchone()[0]


def saved_version(client, name: str, car: dict | None = None) -> tuple[dict, dict]:
    """Create a player with one stored car version: (headers, version)."""
    player = client.post("/api/players", json={"name": name}).json()
    headers = {"X-Player-Id": str(player["id"])}
    created = client.post("/api/cars", json={"name": "car"}, headers=headers).json()
    version = client.post(
        f"/api/cars/{created['id']}/versions",
        json=car or example_car(),
        headers=headers,
    ).json()
    return headers, version
