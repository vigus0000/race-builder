"""Tyre wear and pit stops (docs/physics.md, tyre wear).

A tyre wears with the work its force does, faster when it is too hot. A race is
split into equal stints, one more than there are stops, and a lap stands for the
middle of a stint. None means that nothing wears the tyre.
"""

import math
from collections.abc import Sequence

from app.sim.reliability import hazard


def wear_work_Jpm(
    forces_N: Sequence[float],
    lengths_m: Sequence[float],
    temps_C: Sequence[float],
    temp_opt_C: float,
    hot_margin_K: float,
    hot_doubling_K: float,
) -> float:
    """The wearing work of an axle's tyres per metre, over segments."""
    work = sum(
        abs(force)
        * length
        * 2 ** (max(0.0, temp - temp_opt_C - hot_margin_K) / hot_doubling_K)
        for force, length, temp in zip(forces_N, lengths_m, temps_C)
    )
    return work / sum(lengths_m)


def tyre_life_m(capacity_J: float, work_Jpm: float) -> float | None:
    return capacity_J / work_Jpm if work_Jpm > 0 else None


def stint_m(race_m: float, stops: int) -> float:
    return race_m / (stops + 1)


def fewest_stops(life_m: float | None, race_m: float, max_stops: int) -> int:
    """At least one; max_stops even when that is not enough."""
    for stops in range(1, max_stops):
        if life_m is None or life_m >= stint_m(race_m, stops):
            return stops
    return max_stops


def grip_factor(life_m: float | None, stint: float, grip_loss: float) -> float:
    """What is left of the grip in the middle of a stint."""
    if life_m is None:
        return 1.0
    return 1.0 - grip_loss * min(1.0, stint / 2 / life_m)


def tyre_reliability(
    life_m: float | None,
    shortest_stint_m: float,
    span: float,
    sharpness: float,
    failure_at_limit: float,
) -> float:
    """The chance that a tyre lasts. Only one that cannot cover the shortest
    stint may fail; at the limit of that excess it is as likely as other parts.
    """
    if life_m is None:
        return 1.0
    excess = (shortest_stint_m / life_m - 1.0) / span
    return math.exp(-hazard(excess, sharpness, failure_at_limit))
