"""Cost of a car (docs/contract.md section 9.3). The frontend computes the same."""

import sqlite3
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from app.db.parts_seed import BUDGET_LIMIT
from app.db.repositories import parts_catalog
from app.db.repositories.parts_catalog import PartRow
from app.schemas.car import CarSpec

# Absorbs binary rounding when the cost equals the limit.
_TOLERANCE = 1e-6


@dataclass(frozen=True)
class Quote:
    total: float
    remaining: float
    over: bool
    invalid: tuple[str, ...]
    """Paths whose value the catalog does not sell, sorted."""


def _fields(parts: Iterable[PartRow]) -> dict[str, list[PartRow]]:
    fields: dict[str, list[PartRow]] = {}
    for row in parts:
        fields.setdefault(row.key.partition("=")[0], []).append(row)
    return fields


def _value(car: Mapping, path: str):
    for name in path.split("."):
        car = car[name]
    return car


def _cost(path: str, rows: list[PartRow], value) -> float | None:
    """The cost of one field, or None when the catalog does not sell the value."""
    row = rows[0]
    if "=" in row.key:
        chosen = f"{path}={value}"
        return next((r.cost for r in rows if r.key == chosen), None)
    if row.min_value is None:
        return row.cost
    if not row.min_value <= value <= row.max_value:
        return None
    span = row.max_value - row.min_value
    return row.cost * (value - row.min_value) / span if span else 0.0


def quote(parts: Iterable[PartRow], car: Mapping, limit: float) -> Quote:
    total = 0.0
    invalid = []
    for path, rows in sorted(_fields(parts).items()):
        cost = _cost(path, rows, _value(car, path))
        if cost is None:
            invalid.append(path)
        else:
            total += cost
    return Quote(total, limit - total, total - limit > _TOLERANCE, tuple(invalid))


def problems(
    parts: list[PartRow], car: Mapping, limit: float
) -> list[tuple[str, str]]:
    """Why a car cannot be saved or tested, as (path, reason). Empty when it can."""
    result = quote(parts, car, limit)
    fields = _fields(parts)
    found = []
    for path in result.invalid:
        row = fields[path][0]
        if "=" in row.key:
            found.append((path, "零件目錄沒有這個選項"))
        else:
            found.append((path, f"超出可調範圍 {row.min_value} 到 {row.max_value}"))
    if result.over:
        found.append(("budget", f"花費 {result.total:.1f} 超過預算 {limit:.1f}"))
    return found


def check(conn: sqlite3.Connection, spec: CarSpec) -> list[tuple[str, str]]:
    """The problems of a car against the catalog and budget in the database."""
    parts = parts_catalog.list_all(conn)
    return problems(parts, spec.model_dump(mode="json"), BUDGET_LIMIT)
