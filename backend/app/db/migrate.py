"""Schema migrations tracked with PRAGMA user_version."""

import sqlite3
from contextlib import closing
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def _version(script: Path) -> int:
    """Return NNNN from a file named NNNN_description.sql."""
    return int(script.name.split("_", 1)[0])


def migrate(db_path: Path, migrations_dir: Path = MIGRATIONS_DIR) -> None:
    """Create the database if needed and apply every migration newer than it.

    Each migration and its version bump are committed together, so a failing
    script leaves the database at the previous version. Migration files must not
    contain their own BEGIN or COMMIT.
    """
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path, isolation_level=None)) as conn:
        current = conn.execute("PRAGMA user_version").fetchone()[0]
        for script in sorted(migrations_dir.glob("*.sql"), key=_version):
            version = _version(script)
            if version <= current:
                continue
            sql = script.read_text(encoding="utf-8")
            # Closing the connection after an error rolls the transaction back.
            conn.executescript(
                f"BEGIN;\n{sql}\n;\nPRAGMA user_version = {version};\nCOMMIT;"
            )
