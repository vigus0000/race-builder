"""The line a lap is driven along: nodes joined by segments.

Full fidelity keeps the samples of the track. Fast fidelity merges samples of
nearly the same curvature into longer segments, so corners keep their radius and
the lap still turns through the same angle.
"""

import math
from bisect import bisect_right
from typing import NamedTuple

from app.schemas.track import Track


class Path(NamedTuple):
    nodes_m: list[float]  # n + 1 distances; the last node closes the lap
    ds_m: list[float]  # n segment lengths
    x_m: list[float]  # n + 1
    y_m: list[float]  # n + 1
    curvature_1pm: list[float]  # n
    grade: list[float]  # n
    bank_rad: list[float]  # n
    friction_scale: list[float]  # n
    uniform_ds_m: float | None  # set when every segment has this length

    def locate(self, s_m: float) -> tuple[int, float]:
        """The segment holding s_m and the share of that segment before it."""
        last = len(self.ds_m) - 1
        if self.uniform_ds_m is not None:
            i = min(int(s_m / self.uniform_ds_m), last)
            return i, s_m / self.uniform_ds_m - i
        i = min(bisect_right(self.nodes_m, s_m) - 1, last)
        return i, (s_m - self.nodes_m[i]) / self.ds_m[i]


def full_path(track: Track) -> Path:
    n, ds = len(track.curvature_1pm), track.ds_m
    return Path(
        nodes_m=[i * ds for i in range(n + 1)],
        ds_m=[ds] * n,
        x_m=track.x_m + track.x_m[:1],
        y_m=track.y_m + track.y_m[:1],
        curvature_1pm=track.curvature_1pm,
        grade=track.grade,
        bank_rad=track.bank_rad,
        friction_scale=track.friction_scale,
        uniform_ds_m=ds,
    )


def _edges(curvature: list[float], ds: float, longest: float, tolerance: float):
    """Segment boundaries, counted in track samples (they may be fractional)."""
    starts = [0]
    for i, kappa in enumerate(curvature):
        if abs(kappa - curvature[starts[-1]]) > tolerance:
            starts.append(i)
    edges = [0.0]
    for first, end in zip(starts, starts[1:] + [len(curvature)]):
        count = end - first
        parts = max(1, math.ceil(count * ds / longest - 1e-9))
        edges += [first + count * j / parts for j in range(1, parts + 1)]
    return edges


def _average(values: list[float], low: float, high: float) -> float:
    """Mean of piecewise constant samples between two positions in samples."""
    total, i = 0.0, int(low)
    while i < high - 1e-9:
        total += values[i] * (min(high, i + 1) - max(low, i))
        i += 1
    return total / (high - low)


def _interpolate(values: list[float], position: float) -> float:
    """A coordinate at a position in samples on a closed track."""
    i = int(position)
    a, b = values[i % len(values)], values[(i + 1) % len(values)]
    return a + (b - a) * (position - i)


def coarse_path(track: Track, longest_m: float, tolerance_1pm: float) -> Path:
    """Segments of at most longest_m that keep the corners of the track."""
    ds = track.ds_m
    edges = _edges(track.curvature_1pm, ds, longest_m, tolerance_1pm)
    spans = list(zip(edges, edges[1:]))

    def mean(values: list[float]) -> list[float]:
        return [_average(values, low, high) for low, high in spans]

    return Path(
        nodes_m=[edge * ds for edge in edges],
        ds_m=[(high - low) * ds for low, high in spans],
        x_m=[_interpolate(track.x_m, edge) for edge in edges],
        y_m=[_interpolate(track.y_m, edge) for edge in edges],
        curvature_1pm=mean(track.curvature_1pm),
        grade=mean(track.grade),
        bank_rad=mean(track.bank_rad),
        friction_scale=mean(track.friction_scale),
        uniform_ds_m=None,
    )
