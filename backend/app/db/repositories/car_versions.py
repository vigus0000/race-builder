"""Append-only history of car designs."""

import json
import sqlite3
from dataclasses import dataclass

from app.schemas.car import CarSpec
from app.schemas.hashing import canonical_json, load_car_spec, spec_hash

_COLUMNS = "id, car_id, version, schema_version, spec_json, spec_hash"


@dataclass(frozen=True)
class CarVersionRow:
    id: int
    car_id: int
    version: int
    schema_version: int
    """Version of the stored JSON; spec is always migrated to the current one."""
    spec_hash: str
    spec: CarSpec


def _from_row(row: sqlite3.Row) -> CarVersionRow:
    return CarVersionRow(
        id=row["id"],
        car_id=row["car_id"],
        version=row["version"],
        schema_version=row["schema_version"],
        spec_hash=row["spec_hash"],
        spec=load_car_spec(json.loads(row["spec_json"])),
    )


def create(conn: sqlite3.Connection, car_id: int, spec: CarSpec) -> CarVersionRow:
    """Store spec as the next version of the car."""
    # A single statement, so two writers cannot take the same version number.
    cursor = conn.execute(
        "INSERT INTO car_versions"
        " (car_id, version, schema_version, spec_json, spec_hash)"
        " SELECT ?, COALESCE(MAX(version), 0) + 1, ?, ?, ?"
        " FROM car_versions WHERE car_id = ?",
        (car_id, spec.schema_version, canonical_json(spec), spec_hash(spec), car_id),
    )
    return get(conn, cursor.lastrowid)


def get(conn: sqlite3.Connection, version_id: int) -> CarVersionRow | None:
    row = conn.execute(
        f"SELECT {_COLUMNS} FROM car_versions WHERE id = ?", (version_id,)
    ).fetchone()
    return None if row is None else _from_row(row)


def list_by_car(conn: sqlite3.Connection, car_id: int) -> list[CarVersionRow]:
    rows = conn.execute(
        f"SELECT {_COLUMNS} FROM car_versions WHERE car_id = ? ORDER BY version",
        (car_id,),
    )
    return [_from_row(row) for row in rows]
