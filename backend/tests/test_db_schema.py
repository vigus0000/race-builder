"""Tables and constraints created by the migrations."""

import sqlite3

import pytest

from contract_helpers import REPO_ROOT, example_car, memory_db, validate_car

MIGRATIONS_DIR = REPO_ROOT / "backend" / "app" / "db" / "migrations"
S1_TABLES = {"players", "cars", "car_versions", "calibration", "parts_catalog"}


def test_first_migration_is_001_init():
    assert (MIGRATIONS_DIR / "001_init.sql").is_file()
    assert not (MIGRATIONS_DIR / "0001_init.sql").exists()


def test_migrations_create_the_tables():
    with memory_db() as conn:
        rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        tables = {row[0] for row in rows}

    assert S1_TABLES <= tables


def test_foreign_keys_are_enforced():
    with memory_db() as conn:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def insert_version(conn):
    from app.db.repositories import car_versions, cars, players

    player = players.create(conn, "alice")
    car = cars.create(conn, player.id, "first")
    return car_versions.create(conn, car.id, validate_car(example_car()))


@pytest.mark.parametrize(
    "assignment",
    [
        "spec_json = '{}'",
        "spec_json = spec_json",
        "spec_hash = 'x'",
        "version = 99",
        "schema_version = 99",
        "car_id = car_id",
    ],
)
def test_car_versions_cannot_be_updated(assignment):
    with memory_db() as conn:
        insert_version(conn)
        before = [tuple(row) for row in conn.execute("SELECT * FROM car_versions")]

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(f"UPDATE car_versions SET {assignment}")

        after = [tuple(row) for row in conn.execute("SELECT * FROM car_versions")]

    assert after == before


COPY_COLUMNS = "car_id, version, schema_version, spec_json, spec_hash"


@pytest.mark.parametrize(
    "statement",
    [
        "DELETE FROM car_versions",
        # Same id.
        "INSERT OR REPLACE INTO car_versions (id, " + COPY_COLUMNS + ")"
        " SELECT id, car_id, version, schema_version, '{}', 'x' FROM car_versions",
        # New id, same car and version number.
        "REPLACE INTO car_versions (" + COPY_COLUMNS + ")"
        " SELECT car_id, version, schema_version, '{}', 'x' FROM car_versions",
        # Same id, moved to another version number.
        "REPLACE INTO car_versions (id, " + COPY_COLUMNS + ")"
        " SELECT id, car_id, 99, schema_version, '{}', 'x' FROM car_versions",
        "INSERT INTO car_versions (id, " + COPY_COLUMNS + ")"
        " SELECT id, car_id, version, schema_version, spec_json, spec_hash"
        " FROM car_versions WHERE true"
        " ON CONFLICT (id) DO UPDATE SET spec_hash = 'x'",
    ],
    ids=["delete", "replace-id", "replace-number", "replace-move", "upsert"],
)
def test_car_versions_are_append_only(statement):
    with memory_db() as conn:
        insert_version(conn)
        before = [tuple(row) for row in conn.execute("SELECT * FROM car_versions")]

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(statement)

        after = [tuple(row) for row in conn.execute("SELECT * FROM car_versions")]

    assert after == before


@pytest.mark.parametrize(
    "source", [None, "", "   ", "\t\r\n"], ids=["null", "empty", "spaces", "control"]
)
def test_calibration_source_must_not_be_empty(source):
    with memory_db() as conn:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO calibration (key, value, unit, source) VALUES (?, ?, ?, ?)",
                ("air.density", 1.0, "kg/m^3", source),
            )
