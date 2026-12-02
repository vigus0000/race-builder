"""CarSpec schema migrations (docs/contract.md section 8).

Stored data is never rewritten; it is migrated when it is loaded.
"""

from collections.abc import Callable, Mapping

CURRENT_SCHEMA_VERSION = 1


def migrate_v0_to_v1(data: dict) -> dict:
    """Placeholder step: version 0 has the same fields as version 1."""
    return {**data, "schema_version": 1}


_STEPS: dict[int, Callable[[dict], dict]] = {0: migrate_v0_to_v1}


def migrate_car_spec(data: Mapping) -> dict:
    """Return data brought up to the current schema version.

    Raises ValueError if the version is missing or unknown.
    """
    result = dict(data)
    version = result.get("schema_version")
    if type(version) is not int or not (
        version == CURRENT_SCHEMA_VERSION or version in _STEPS
    ):
        raise ValueError(f"unknown schema_version: {version!r}")
    while version != CURRENT_SCHEMA_VERSION:
        result = _STEPS[version](result)
        version = result["schema_version"]
    return result
