"""Migration 002_sim.sql and the data seeded at startup (docs/decisions/0006)."""

import sqlite3

import pytest

from contract_helpers import api_client, file_db, memory_db
from s3_helpers import RESERVED_TRACK, SEEDS

RUN = {
    "sim_hash": "a" * 64,
    "track_id": None,  # filled with the reserved track
    "test_type": "wind",
    "fidelity": "full",
    "model_version": "sim-L2-0.2.0+cal.00000000",
    "scenario_hash": "c" * 64,
    "result_json": "{}",
}


def columns(conn, table: str) -> set[str]:
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}


def reserved_id(conn) -> int:
    row = conn.execute(
        "SELECT id FROM tracks WHERE slug = ?", (RESERVED_TRACK,)
    ).fetchone()
    return row["id"]


def insert_run(conn, **changes) -> None:
    values = {**RUN, **changes}
    if values["track_id"] is None:
        values["track_id"] = reserved_id(conn)
    names = ", ".join(values)
    marks = ", ".join("?" * len(values))
    conn.execute(f"INSERT INTO runs ({names}) VALUES ({marks})", list(values.values()))


def test_the_migration_is_named_002_sim():
    from app.db.migrate import MIGRATIONS_DIR

    assert (MIGRATIONS_DIR / "002_sim.sql").is_file()


def test_migration_creates_tracks_and_runs():
    with memory_db() as conn:
        assert {"id", "slug", "data_json"} <= columns(conn, "tracks")
        assert {"id", *RUN} <= columns(conn, "runs")


def test_migration_inserts_only_the_reserved_track():
    with memory_db() as conn:
        rows = conn.execute("SELECT slug, data_json FROM tracks").fetchall()

    assert [tuple(row) for row in rows] == [(RESERVED_TRACK, None)]


def test_a_cache_key_is_stored_once():
    with memory_db() as conn:
        insert_run(conn)
        with pytest.raises(sqlite3.IntegrityError):
            insert_run(conn, result_json='{"other": 1}')


@pytest.mark.parametrize(
    "column, value",
    [
        ("sim_hash", "b" * 64),
        ("test_type", "corner"),
        ("fidelity", "fast"),
        ("model_version", "sim-L2-0.3.0+cal.00000000"),
        ("scenario_hash", "d" * 64),
    ],
)
def test_each_part_of_the_key_separates_runs(column, value):
    with memory_db() as conn:
        insert_run(conn)
        insert_run(conn, **{column: value})

        assert conn.execute("SELECT count(*) FROM runs").fetchone()[0] == 2


def test_the_track_is_part_of_the_key():
    with memory_db() as conn:
        insert_run(conn)
        other = conn.execute(
            "INSERT INTO tracks (slug, data_json) VALUES ('other', '{}')"
        ).lastrowid
        insert_run(conn, track_id=other)

        assert conn.execute("SELECT count(*) FROM runs").fetchone()[0] == 2


@pytest.mark.parametrize(
    "changes",
    [{"track_id": 999999}, {"test_type": "drag"}, {"fidelity": "rough"}],
    ids=["unknown track", "unknown test type", "unknown fidelity"],
)
def test_invalid_runs_are_rejected(changes):
    with memory_db() as conn:
        insert_run(conn)  # the table accepts a valid row
        with pytest.raises(sqlite3.IntegrityError):
            insert_run(conn, sim_hash="e" * 64, **changes)


def test_only_the_reserved_track_may_lack_data():
    with memory_db() as conn:
        conn.execute("INSERT INTO tracks (slug, data_json) VALUES ('real', '{}')")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO tracks (slug, data_json) VALUES ('empty', NULL)")


def calibration_rows(conn) -> list[tuple]:
    from app.db.repositories import calibration

    return [
        (row.key, row.value, row.unit, row.source) for row in calibration.list_all(conn)
    ]


def seeded_rows() -> list[tuple]:
    from app.db.calibration_seed import seed_calibration

    with memory_db() as conn:
        seed_calibration(conn)
        return calibration_rows(conn)


def test_startup_writes_the_calibration(tmp_path):
    db_path = tmp_path / "app.db"
    with api_client(db_path):
        pass

    with file_db(db_path) as conn:
        assert calibration_rows(conn) == seeded_rows()


def test_startup_restores_the_calibration_from_the_files(tmp_path):
    db_path = tmp_path / "app.db"
    with api_client(db_path):
        pass
    with file_db(db_path) as conn:
        conn.execute(
            "UPDATE calibration SET value = value + 1 WHERE key = 'tire.start_temp_C'"
        )
    with api_client(db_path):
        pass

    with file_db(db_path) as conn:
        assert calibration_rows(conn) == seeded_rows()


def test_startup_adds_three_tracks_and_restarting_keeps_them(tmp_path):
    db_path = tmp_path / "app.db"
    query = "SELECT id, slug, data_json FROM tracks ORDER BY id"
    with api_client(db_path):
        pass
    with file_db(db_path) as conn:
        first = [tuple(row) for row in conn.execute(query)]
    with api_client(db_path):
        pass
    with file_db(db_path) as conn:
        second = [tuple(row) for row in conn.execute(query)]

    assert {slug for _, slug, _ in first} == {RESERVED_TRACK, *SEEDS}
    assert second == first
