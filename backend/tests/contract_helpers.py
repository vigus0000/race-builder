"""Shared helpers for the contract tests.

Application modules are imported inside the helpers so that every test reports
its own result.
"""

import copy
import json
import math
from contextlib import contextmanager
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = REPO_ROOT / "shared" / "fixtures"

CAR_FIXTURES = [
    "cars/example.json",
    "cars/sample_low_downforce.json",
    "cars/sample_mid_downforce.json",
    "cars/sample_high_downforce.json",
]


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def example_car() -> dict:
    return load_fixture("cars/example.json")


def _locate(data, path: str):
    """Return (container, key) for a dotted path such as aero.front_wing.area_m2."""
    parts = path.split(".")
    for part in parts[:-1]:
        data = data[int(part)] if isinstance(data, list) else data[part]
    last = parts[-1]
    return data, int(last) if isinstance(data, list) else last


def get_value(data: dict, path: str):
    container, key = _locate(data, path)
    return container[key]


def with_values(data: dict, changes: dict) -> dict:
    """Return a deep copy of data with the given dotted paths replaced."""
    result = copy.deepcopy(data)
    for path, value in changes.items():
        container, key = _locate(result, path)
        container[key] = value
    return result


def without(data: dict, path: str) -> dict:
    result = copy.deepcopy(data)
    container, key = _locate(result, path)
    del container[key]
    return result


def below(value: float) -> float:
    return math.nextafter(value, -math.inf)


def above(value: float) -> float:
    return math.nextafter(value, math.inf)


def validate_car(data: dict):
    from app.schemas import CarSpec

    return CarSpec.model_validate(data)


def assert_car_rejected(data: dict) -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        validate_car(data)


def validate_track(data: dict):
    from app.schemas import Track

    return Track.model_validate(data)


def assert_track_rejected(data: dict) -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        validate_track(data)


def circle_track(n: int = 40, ds: float = 2.0, direction: int = 1) -> dict:
    """A closed circular track. direction 1 turns left, -1 turns right."""
    radius = n * ds / (2 * math.pi)
    angles = [2 * math.pi * i / n for i in range(n)]
    return {
        "schema_version": 1,
        "slug": "test-circle",
        "name": "Test circle",
        "source": "original",
        "downforce_class": "mid",
        "closed": True,
        "ds_m": ds,
        "x_m": [radius * math.sin(a) for a in angles],
        "y_m": [direction * radius * (1.0 - math.cos(a)) for a in angles],
        "curvature_1pm": [direction / radius] * n,
        "grade": [0.0] * n,
        "bank_rad": [0.0] * n,
        "friction_scale": [1.0] * n,
        "sectors": [
            {"name": "S1", "start_s_m": 0.0},
            {"name": "S2", "start_s_m": n * ds / 2},
        ],
    }


def validate_result(data: dict):
    from pydantic import TypeAdapter

    from app.schemas import SimResult

    return TypeAdapter(SimResult).validate_python(data)


def assert_result_rejected(data: dict) -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        validate_result(data)


@contextmanager
def memory_db():
    """An in-memory database with all migrations applied."""
    from app.db.connection import connect
    from app.db.migrate import apply_migrations

    conn = connect(":memory:")
    try:
        apply_migrations(conn)
        yield conn
    finally:
        conn.close()


@contextmanager
def api_client(db_path: Path, **client_options):
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app(db_path=db_path), **client_options) as client:
        yield client


@contextmanager
def file_db(db_path: Path):
    """A second connection to the database used by the API under test."""
    from app.db.connection import connect

    conn = connect(db_path)
    try:
        yield conn
    finally:
        conn.close()


def assert_error(response, status: int, code: str) -> list:
    """Check the error body of contract section 9.2 and return its details."""
    assert response.status_code == status, response.text
    body = response.json()
    assert set(body) == {"error"}
    error = body["error"]
    assert set(error) == {"code", "message", "details"}
    assert error["code"] == code
    assert isinstance(error["message"], str) and error["message"]
    assert isinstance(error["details"], list)
    for detail in error["details"]:
        assert set(detail) == {"path", "reason"}
        assert isinstance(detail["path"], str)
        assert isinstance(detail["reason"], str) and detail["reason"]
    return error["details"]
