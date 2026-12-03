"""Identical inputs give bit identical output, and the core stays pure."""

import ast
import os
import subprocess
import sys
from pathlib import Path

import pytest

from contract_helpers import REPO_ROOT
from sim_helpers import LEVELS, all_tests, car, project_calibration, run

BACKEND = REPO_ROOT / "backend"
SIM = BACKEND / "app" / "sim"
FORBIDDEN = {
    "sqlite3",
    "app.db",
    "app.api",
    "app.main",
    "fastapi",
    "socket",
    "urllib",
    "http",
    "requests",
    "httpx",
    "random",
    "secrets",
    "time",
    "datetime",
    "os",
    "pathlib",
}

SCRIPT = """
import sys
sys.path[:0] = [{backend!r}, {tests!r}, {sim_tests!r}]
from sim_helpers import all_tests, car, run
for name, test in all_tests().items():
    print(run(car(), test).model_dump_json())
"""


@pytest.mark.parametrize("level", LEVELS)
@pytest.mark.parametrize("name", ["wind", "straight", "corner", "lap"])
def test_repeated_runs_are_identical(level, name):
    spec = car()
    before = spec.model_dump_json()

    first = run(spec, all_tests()[name], level).model_dump_json()
    second = run(spec, all_tests()[name], level).model_dump_json()

    assert first == second
    assert spec.model_dump_json() == before, "the input must not be modified"


def test_runs_are_identical_across_processes():
    project_calibration()  # fail here, in this process, if the core is missing
    script = SCRIPT.format(
        backend=str(BACKEND),
        tests=str(BACKEND / "tests"),
        sim_tests=str(Path(__file__).parent),
    )

    outputs = [
        subprocess.run(
            [sys.executable, "-c", script],
            env={**os.environ, "PYTHONHASHSEED": seed},
            capture_output=True,
            check=True,
        ).stdout
        for seed in ("1", "2")
    ]

    assert outputs[0] == outputs[1]
    assert outputs[0]


def imported_modules(path: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


def test_physics_core_does_no_io():
    assert (SIM / "api.py").exists(), "the physics core is not there yet"

    for path in SIM.rglob("*.py"):
        for name in imported_modules(path):
            bad = [f for f in FORBIDDEN if name == f or name.startswith(f"{f}.")]
            assert not bad, f"{path.name} imports {name}"
        assert "open(" not in path.read_text(encoding="utf-8"), path.name
