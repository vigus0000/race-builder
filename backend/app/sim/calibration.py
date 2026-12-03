"""Calibration values handed to the physics core.

The core takes every tunable number from here and has no fallback values.
"""

import hashlib
import json
from collections.abc import Iterable


class MissingCalibration(LookupError):
    def __init__(self, key: str):
        super().__init__(f"missing calibration value: {key}")
        self.key = key


class Calibration:
    """An immutable set of (key, value, unit, source) entries."""

    def __init__(self, entries: Iterable[tuple[str, float, str, str]]):
        self._entries = {}
        for key, value, unit, source in entries:
            if not source.strip():
                raise ValueError(f"calibration value {key} has no source")
            self._entries[key] = (float(value), unit, source)

    @classmethod
    def from_rows(cls, rows: Iterable) -> "Calibration":
        """Build from rows that have key, value, unit and source."""
        return cls((row.key, row.value, row.unit, row.source) for row in rows)

    def value(self, key: str) -> float:
        try:
            return self._entries[key][0]
        except KeyError:
            raise MissingCalibration(key) from None

    def _rows(self) -> list[tuple[str, float, str, str]]:
        return [(key, *self._entries[key]) for key in sorted(self._entries)]

    def with_value(self, key: str, value: float) -> "Calibration":
        if key not in self._entries:
            raise MissingCalibration(key)
        return Calibration(
            (k, value if k == key else v, unit, source)
            for k, v, unit, source in self._rows()
        )

    def without(self, key: str) -> "Calibration":
        return Calibration(row for row in self._rows() if row[0] != key)

    @property
    def hash8(self) -> str:
        text = json.dumps(self._rows(), ensure_ascii=False, allow_nan=False)
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]
