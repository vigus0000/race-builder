"""Layering and generated types of the simulation API."""

import ast
import re

import pytest

from contract_helpers import REPO_ROOT

APP = REPO_ROOT / "backend" / "app"


def imported_modules(path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    return names


def test_api_and_services_only_call_the_physics_core():
    services = APP / "services"
    assert services.is_dir()

    offenders = [
        f"{path.name}: {name}"
        for folder in (APP / "api", services)
        for path in folder.glob("*.py")
        for name in imported_modules(path)
        # Only the public package: no formulas, and no maths of their own.
        if name == "math" or name.startswith("app.sim.")
    ]

    assert offenders == []


@pytest.mark.parametrize(
    "name",
    [
        "SimRequest",
        "SimResponse",
        "EstimateRequest",
        "EstimateResult",
        "Metrics",
        "TrackSummary",
        "RunRecord",
    ],
)
def test_frontend_types_declare_the_new_bodies(name):
    from app.gen_types import render_types

    assert re.search(rf"^export (interface|type) {name}\b", render_types(), re.MULTILINE)


@pytest.mark.parametrize(
    "path",
    [
        "/api/simulate",
        "/api/estimate",
        "/api/tracks",
        "/api/tracks/{slug}",
        "/api/runs/{run_id}",
    ],
)
def test_openapi_lists_the_new_endpoints(path):
    from app.main import app

    assert path in app.openapi()["paths"]
