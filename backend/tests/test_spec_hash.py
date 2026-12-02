"""spec_hash: docs/contract.md section 7.1."""

import hashlib
import json
import math
import re

import pytest

from contract_helpers import (
    CAR_FIXTURES,
    above,
    example_car,
    get_value,
    load_fixture,
    validate_car,
    with_values,
)

# SHA-256 of the canonical JSON of shared/fixtures/cars/example.json, computed
# with the standard library only.
EXAMPLE_HASH = "5e5de06dd12ddfb36a71e6804bd35fcd2f02c20c3ea3302e6e5cbb6a9e4c1a06"


def spec_hash(spec) -> str:
    from app.schemas.hashing import spec_hash as implementation

    return implementation(spec)


def reference_hash(data: dict) -> str:
    """Section 7.1 steps 4 and 5, for data that is already in canonical form."""
    text = json.dumps(
        data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def reverse_keys(value):
    if isinstance(value, dict):
        return {key: reverse_keys(value[key]) for key in reversed(list(value))}
    if isinstance(value, list):
        return [reverse_keys(item) for item in value]
    return value


def smallest_changes() -> list[tuple[str, object]]:
    """One smallest valid change for every field that is allowed to vary.

    schema_version and unlocks have a single legal value. aspiration cannot
    change alone and has its own test.
    """
    enum_changes = {
        "chassis.monocoque_material": "titanium",
        "chassis.suspension_type": "pullrod",
        "tires.compound": "soft",
        "brakes.material": "steel",
        "livery.pattern": "solid",
    }
    changes: list[tuple[str, object]] = []

    def visit(value, path: str) -> None:
        if path in ("schema_version", "unlocks", "power_unit.aspiration"):
            return
        if isinstance(value, dict):
            for key, item in value.items():
                visit(item, f"{path}.{key}" if path else key)
        elif isinstance(value, list):
            for index, item in enumerate(value):
                visit(item, f"{path}.{index}")
        elif path in enum_changes:
            changes.append((path, enum_changes[path]))
        elif isinstance(value, str):
            changes.append((path, value[:-1] + ("0" if value[-1] != "0" else "1")))
        elif path == "power_unit.cylinders":
            # The example car is at the minimum.
            changes.append((path, value + 1))
        elif isinstance(value, int):
            changes.append((path, value - 1))
        else:
            changes.append((path, above(value)))

    visit(example_car(), "")
    return changes


@pytest.mark.parametrize("name", CAR_FIXTURES)
def test_hash_follows_the_contract_algorithm(name):
    data = load_fixture(name)

    assert spec_hash(validate_car(data)) == reference_hash(data)


def test_hash_of_the_example_car_is_pinned():
    result = spec_hash(example_car())

    assert re.fullmatch(r"[0-9a-f]{64}", result)
    assert result == EXAMPLE_HASH


def test_dict_and_model_give_the_same_hash():
    assert spec_hash(example_car()) == spec_hash(validate_car(example_car()))


def test_key_order_and_whitespace_do_not_matter():
    compact = json.dumps(example_car(), separators=(",", ":"))
    spread = json.dumps(reverse_keys(example_car()), indent=8)

    assert spec_hash(json.loads(compact)) == spec_hash(json.loads(spread))


def test_integer_and_float_spelling_do_not_matter():
    data = with_values(
        example_car(),
        {
            "power_unit.max_rpm": 15000,
            "power_unit.boost_ratio": 3,
            "power_unit.gear_ratios.0": 12,
            "weight.ballast_mass_kg": 0,
        },
    )

    assert spec_hash(data) == spec_hash(example_car())


def test_negative_zero_equals_zero():
    data = with_values(example_car(), {"weight.ballast_mass_kg": -0.0})
    assert math.copysign(1.0, get_value(data, "weight.ballast_mass_kg")) == -1.0

    assert spec_hash(data) == spec_hash(example_car())


def test_color_case_does_not_matter():
    data = with_values(example_car(), {"livery.primary_color": "#D4202A"})

    assert spec_hash(data) == spec_hash(example_car())


@pytest.mark.parametrize("path, value", smallest_changes())
def test_smallest_change_of_any_field_changes_the_hash(path, value):
    changed = with_values(example_car(), {path: value})

    assert spec_hash(changed) != spec_hash(example_car())


def test_changing_aspiration_changes_the_hash():
    turbo = with_values(example_car(), {"power_unit.boost_ratio": above(1.0)})
    natural = with_values(
        example_car(),
        {"power_unit.aspiration": "na", "power_unit.boost_ratio": 1.0},
    )

    assert spec_hash(natural) != spec_hash(turbo)


def test_invalid_spec_has_no_hash():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        spec_hash(with_values(example_car(), {"power_unit.cylinders": 1}))


def test_old_spec_is_migrated_before_hashing():
    old = with_values(example_car(), {"schema_version": 0})

    assert spec_hash(old) == spec_hash(example_car())


def test_v0_to_v1_migration_only_changes_the_version():
    from app.schemas.migrations import migrate_v0_to_v1

    old = with_values(example_car(), {"schema_version": 0})
    snapshot = json.dumps(old, sort_keys=True)

    assert migrate_v0_to_v1(old) == example_car()
    assert json.dumps(old, sort_keys=True) == snapshot, "input must not be modified"


def test_current_version_passes_through_migration_unchanged():
    from app.schemas.migrations import migrate_car_spec

    assert migrate_car_spec(example_car()) == example_car()


@pytest.mark.parametrize("version", [2, -1, None])
def test_unknown_version_cannot_be_migrated(version):
    from app.schemas.migrations import migrate_car_spec

    with pytest.raises(ValueError):
        migrate_car_spec(with_values(example_car(), {"schema_version": version}))
