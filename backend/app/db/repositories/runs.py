"""Stored simulation results, the cache of docs/contract.md section 7.2."""

import sqlite3
from dataclasses import astuple, dataclass


@dataclass(frozen=True)
class RunKey:
    sim_hash: str
    track_id: int
    test_type: str
    fidelity: str
    model_version: str
    scenario_hash: str


@dataclass(frozen=True)
class RunRow:
    id: int
    result_json: str


_MATCH = (
    "sim_hash = ? AND track_id = ? AND test_type = ? AND fidelity = ?"
    " AND model_version = ? AND scenario_hash = ?"
)


def find(conn: sqlite3.Connection, key: RunKey) -> RunRow | None:
    row = conn.execute(
        f"SELECT id, result_json FROM runs WHERE {_MATCH}", astuple(key)
    ).fetchone()
    return None if row is None else RunRow(*row)


def save(conn: sqlite3.Connection, key: RunKey, result_json: str) -> RunRow:
    """Store a result. If another request stored the key first, keep that one."""
    conn.execute(
        "INSERT INTO runs (sim_hash, track_id, test_type, fidelity, model_version,"
        " scenario_hash, result_json) VALUES (?, ?, ?, ?, ?, ?, ?)"
        " ON CONFLICT (sim_hash, track_id, test_type, fidelity, model_version,"
        " scenario_hash) DO NOTHING",
        (*astuple(key), result_json),
    )
    return find(conn, key)


def get(conn: sqlite3.Connection, run_id: int) -> RunRow | None:
    row = conn.execute(
        "SELECT id, result_json FROM runs WHERE id = ?", (run_id,)
    ).fetchone()
    return None if row is None else RunRow(*row)
