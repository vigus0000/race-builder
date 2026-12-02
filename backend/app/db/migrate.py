"""Schema migrations tracked with PRAGMA user_version."""

import sqlite3
from contextlib import closing
from pathlib import Path

from app.db.connection import connect

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def _version(script: Path) -> int:
    """Return NNN from a file named NNN_description.sql."""
    return int(script.name.split("_", 1)[0])


def apply_migrations(
    conn: sqlite3.Connection, migrations_dir: Path = MIGRATIONS_DIR
) -> None:
    """Apply every migration newer than the database.

    Each migration and its version bump are committed together, so a failing
    script leaves the database at the previous version. Migration files must not
    contain their own transaction statements.
    """
    current = conn.execute("PRAGMA user_version").fetchone()[0]
    for script in sorted(migrations_dir.glob("*.sql"), key=_version):
        version = _version(script)
        if version <= current:
            continue
        sql = script.read_text(encoding="utf-8")
        try:
            conn.executescript(
                f"BEGIN;\n{sql}\n;\nPRAGMA user_version = {version};\nCOMMIT;"
            )
        except sqlite3.Error:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise


def migrate(db_path: Path, migrations_dir: Path = MIGRATIONS_DIR) -> None:
    """Create the database file if needed and bring it up to date."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(connect(db_path)) as conn:
        apply_migrations(conn, migrations_dir)
