import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi.testclient import TestClient

MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "app" / "db" / "migrations"


def latest_version() -> int:
    """Migration files are named NNNN_description.sql; NNNN is the version."""
    versions = [int(p.name.split("_", 1)[0]) for p in MIGRATIONS_DIR.glob("*.sql")]
    assert versions, f"no migration files in {MIGRATIONS_DIR}"
    return max(versions)


def user_version(db_path: Path) -> int:
    with closing(sqlite3.connect(db_path)) as conn:
        return conn.execute("PRAGMA user_version").fetchone()[0]


def start_app(db_path: Path) -> None:
    """Run one full startup and shutdown of the application."""
    from app.main import create_app

    with TestClient(create_app(db_path=db_path)):
        pass


def test_startup_creates_database_at_latest_version(tmp_path):
    db_path = tmp_path / "data" / "test.db"

    start_app(db_path)

    assert db_path.is_file()
    assert user_version(db_path) == latest_version()


def test_repeated_startup_does_not_fail(tmp_path):
    db_path = tmp_path / "test.db"

    start_app(db_path)
    start_app(db_path)

    assert user_version(db_path) == latest_version()


def test_migrations_apply_in_version_order(tmp_path):
    from app.db.migrate import migrate

    migrations = tmp_path / "migrations"
    migrations.mkdir()
    # Version 10 depends on version 2, so sorting by file name as text would fail.
    (migrations / "10_add_column.sql").write_text(
        "ALTER TABLE item ADD COLUMN name TEXT;", encoding="utf-8"
    )
    (migrations / "2_create.sql").write_text(
        "CREATE TABLE item (id INTEGER PRIMARY KEY);", encoding="utf-8"
    )
    db_path = tmp_path / "test.db"

    migrate(db_path, migrations)

    assert user_version(db_path) == 10
    with closing(sqlite3.connect(db_path)) as conn:
        columns = [row[1] for row in conn.execute("PRAGMA table_info(item)")]
    assert columns == ["id", "name"]


def test_only_new_migrations_are_applied_and_data_is_kept(tmp_path):
    from app.db.migrate import migrate

    migrations = tmp_path / "migrations"
    migrations.mkdir()
    # No IF NOT EXISTS: running this file a second time would raise.
    (migrations / "0001_create.sql").write_text(
        "CREATE TABLE item (id INTEGER PRIMARY KEY);", encoding="utf-8"
    )
    db_path = tmp_path / "test.db"
    migrate(db_path, migrations)
    with closing(sqlite3.connect(db_path)) as conn:
        conn.execute("INSERT INTO item (id) VALUES (1)")
        conn.commit()

    (migrations / "0002_create_other.sql").write_text(
        "CREATE TABLE other (id INTEGER PRIMARY KEY);", encoding="utf-8"
    )
    migrate(db_path, migrations)
    migrate(db_path, migrations)

    assert user_version(db_path) == 2
    with closing(sqlite3.connect(db_path)) as conn:
        assert conn.execute("SELECT id FROM item").fetchall() == [(1,)]
        assert conn.execute("SELECT COUNT(*) FROM other").fetchone() == (0,)
