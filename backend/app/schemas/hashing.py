"""Canonical JSON and the hashes of docs/contract.md section 7."""

import hashlib
import json
from collections.abc import Mapping

from app.schemas.base import ContractModel
from app.schemas.car import CarSpec
from app.schemas.migrations import migrate_car_spec
from app.schemas.track import Track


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


def _serialise(data: object) -> str:
    return json.dumps(
        _without_negative_zero(data),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _validated(spec: CarSpec | Mapping) -> dict:
    data = spec.model_dump(mode="json") if isinstance(spec, CarSpec) else spec
    return load_car_spec(data).model_dump(mode="json")


def canonical_json(spec: CarSpec | Mapping) -> str:
    return _serialise(_validated(spec))


def spec_hash(spec: CarSpec | Mapping) -> str:
    return _sha256(canonical_json(spec))


def sim_hash(spec: CarSpec | Mapping) -> str:
    """The cache identity of a car (section 7.3): everything but its looks."""
    data = _validated(spec)
    del data["livery"]
    return _sha256(_serialise(data))


def scenario_hash(
    fuel_mode: str, params: ContractModel | None, track: Track | None
) -> str:
    """What else decides a result (section 7.2). params must have its defaults."""
    return _sha256(
        _serialise(
            {
                "fuel_mode": fuel_mode,
                "params": None if params is None else params.model_dump(mode="json"),
                "track": None
                if track is None
                else _sha256(_serialise(track.model_dump(mode="json"))),
            }
        )
    )
