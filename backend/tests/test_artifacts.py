"""Committed generated files: docs/contract.md section 12.

To refresh them after an agreed contract change:
    python -m app.schemas.export    (shared/contract.schema.json)
    make gen-types                  (frontend/src/api/types.ts)
"""

import json
import re

import pytest

from contract_helpers import REPO_ROOT

SCHEMA_FILE = REPO_ROOT / "shared" / "contract.schema.json"
TYPES_FILE = REPO_ROOT / "frontend" / "src" / "api" / "types.ts"


def test_committed_json_schema_is_up_to_date():
    from app.schemas.export import SCHEMA_PATH, render_schema

    assert SCHEMA_PATH == SCHEMA_FILE
    assert SCHEMA_FILE.read_text(encoding="utf-8") == render_schema()


def test_json_schema_covers_the_three_contract_models():
    from app.schemas.export import render_schema

    schema = json.loads(render_schema())

    assert set(schema) == {"CarSpec", "Track", "SimResult"}
    assert schema["CarSpec"]["additionalProperties"] is False


def test_committed_frontend_types_are_up_to_date():
    from app.gen_types import TYPES_PATH, render_types

    assert TYPES_PATH == TYPES_FILE
    assert TYPES_FILE.read_text(encoding="utf-8") == render_types()


def test_type_generation_is_deterministic():
    from app.gen_types import render_types

    assert render_types() == render_types()


@pytest.mark.parametrize(
    "name",
    [
        "CarSpec",
        "Track",
        "SimResult",
        "LapResult",
        "StraightResult",
        "CornerResult",
        "WindResult",
        "TimeSeries",
        "ErrorBody",
    ],
)
def test_frontend_types_declare_the_contract_models(name):
    from app.gen_types import render_types

    assert re.search(rf"^export (interface|type) {name}\b", render_types(), re.MULTILINE)


@pytest.mark.parametrize(
    "pattern",
    [
        r"\bboost_ratio: number\b",
        r"\bgear_ratios: number\[\]",
        r"\bunlocks: string\[\]",
        r'"na" \| "turbo"',
        r"\btrack_slug: (string \| null|null)",
    ],
)
def test_frontend_types_keep_snake_case_fields_and_enums(pattern):
    from app.gen_types import render_types

    assert re.search(pattern, render_types())


def test_makefile_has_a_gen_types_target():
    makefile = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")

    assert re.search(r"^gen-types:", makefile, re.MULTILINE)
