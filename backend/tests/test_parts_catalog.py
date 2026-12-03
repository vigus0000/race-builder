"""The catalog written at startup (contract section 9.3, docs/decisions/0008).

Costs are game settings and are not asserted here, only what must always hold.
"""

import json
from functools import lru_cache

import pytest

from contract_helpers import REPO_ROOT, api_client, example_car, file_db, get_value

# Arrays and reserved fields have no row, so they cannot be adjusted.
NOT_ADJUSTABLE = {"schema_version", "unlocks", "power_unit.gear_ratios"}
FREE_FIELDS = {"livery.primary_color", "livery.secondary_color"}
OPTION_FIELDS = {
    "power_unit.cylinders",
    "power_unit.aspiration",
    "aero.front_wing.elements",
    "aero.rear_wing.elements",
    "chassis.monocoque_material",
    "chassis.suspension_type",
    "tires.compound",
    "brakes.material",
    "livery.pattern",
}


@lru_cache(maxsize=None)
def car_schema() -> dict:
    path = REPO_ROOT / "shared" / "contract.schema.json"
    return json.loads(path.read_text(encoding="utf-8"))["CarSpec"]


def leaf_schemas(node: dict | None = None, prefix: str = "") -> dict:
    """The JSON schema of every CarSpec field, by its dotted path."""
    node = node or car_schema()
    fields = {}
    for name, value in node["properties"].items():
        path = f"{prefix}{name}"
        if "$ref" in value:
            nested = car_schema()["$defs"][value["$ref"].rsplit("/", 1)[-1]]
            fields |= leaf_schemas(nested, f"{path}.")
        else:
            fields[path] = value
    return fields


def catalog(db_path) -> list[dict]:
    with api_client(db_path) as client:
        return client.get("/api/parts").json()


@pytest.fixture(scope="module")
def rows(tmp_path_factory) -> list[dict]:
    return catalog(tmp_path_factory.mktemp("catalog") / "app.db")


def fields_of(rows: list[dict]) -> dict[str, list[dict]]:
    fields: dict[str, list[dict]] = {}
    for row in rows:
        fields.setdefault(row["key"].split("=", 1)[0], []).append(row)
    return fields


def test_every_adjustable_field_has_rows(rows):
    assert set(fields_of(rows)) == set(leaf_schemas()) - NOT_ADJUSTABLE


def test_each_field_is_one_kind_of_row(rows):
    options, ranges, free = set(), set(), set()
    for path, group in fields_of(rows).items():
        if all("=" in row["key"] for row in group):
            options.add(path)
            assert all(row["min_value"] is None for row in group), path
        elif group[0]["min_value"] is None:
            free.add(path)
            assert len(group) == 1, path
        else:
            ranges.add(path)
            assert len(group) == 1, path

    assert options == OPTION_FIELDS
    assert free == FREE_FIELDS
    assert ranges == set(leaf_schemas()) - NOT_ADJUSTABLE - options - free


def test_ranges_are_the_validation_ranges(rows):
    schemas = leaf_schemas()
    assert any(row["min_value"] is not None for row in rows)
    for row in rows:
        if row["min_value"] is None:
            continue
        schema = schemas[row["key"]]
        assert row["min_value"] == schema["minimum"], row["key"]
        assert row["max_value"] == schema["maximum"], row["key"]


def test_options_are_all_the_valid_values(rows):
    schemas = leaf_schemas()
    assert OPTION_FIELDS <= set(fields_of(rows))
    for path, group in fields_of(rows).items():
        if path not in OPTION_FIELDS:
            continue
        schema = schemas[path]
        if "enum" in schema:
            valid = set(schema["enum"])
        else:
            valid = {str(n) for n in range(schema["minimum"], schema["maximum"] + 1)}
        assert {row["key"].split("=", 1)[1] for row in group} == valid, path


@pytest.mark.parametrize(
    "path", ["power_unit.displacement_m3", "tires.width_m", "cooling.radiator_area_m2"]
)
def test_hardware_has_a_price(rows, path):
    (row,) = fields_of(rows)[path]

    assert row["cost"] > 0
    assert row["min_value"] <= get_value(example_car(), path) <= row["max_value"]


def test_a_restart_rewrites_the_catalog(tmp_path):
    db_path = tmp_path / "app.db"
    first = catalog(db_path)
    with file_db(db_path) as conn:
        conn.execute("UPDATE parts_catalog SET cost = cost + 1000")
        conn.execute("INSERT INTO parts_catalog (key, cost) VALUES ('old.part', 1)")

    assert first != []
    assert catalog(db_path) == first
