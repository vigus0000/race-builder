"""Canonical JSON and spec_hash (docs/contract.md section 7.1)."""

import hashlib
import json
from collections.abc import Mapping

from app.schemas.car import CarSpec
from app.schemas.migrations import migrate_car_spec


def load_car_spec(data: Mapping) -> CarSpec:
    """Migrate raw data to the current version, then validate it."""
    return CarSpec.model_validate(migrate_car_spec(data))


def _without_negative_zero(value: object) -> object:
    if isinstance(value, dict):
        return {key: _without_negative_zero(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_without_negative_zero(item) for item in value]
    if isinstance(value, float) and value == 0.0:
        return 0.0
    return value


def canonical_json(spec: CarSpec | Mapping) -> str:
    data = spec.model_dump(mode="json") if isinstance(spec, CarSpec) else spec
    validated = load_car_spec(data).model_dump(mode="json")
    return json.dumps(
        _without_negative_zero(validated),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def spec_hash(spec: CarSpec | Mapping) -> str:
    return hashlib.sha256(canonical_json(spec).encode("utf-8")).hexdigest()
