"""Reliability and damage (docs/physics.md, reliability).

Each part is judged by how far past its threshold it runs: the excess is 0 at
the threshold and 1 at the limit. The hazard of a part grows exponentially with
the excess, so that a little costs little and much costs far more. Nothing is
drawn at random.
"""

import math
from collections.abc import Sequence
from typing import NamedTuple

# Far enough past the limit that failure is certain; keeps the exponential finite.
_EXCESS_CAP = 5.0


class DamageEffects(NamedTuple):
    """What the lap itself suffers."""

    power_factor: float
    retirement_risk: float  # 0 unharmed, 1 out of the race
    retired: bool


INTACT = DamageEffects(1.0, 0.0, False)


def excess(value: float, threshold: float, limit: float) -> float:
    return (value - threshold) / (limit - threshold)


def hazard(excess: float, sharpness: float, failure_at_limit: float) -> float:
    """Of a part held at one excess for the whole race: it fails with the chance
    1 - exp(-hazard), which is failure_at_limit at an excess of 1.
    """
    if excess <= 0:
        return 0.0
    at_limit = -math.log1p(-failure_at_limit)
    grown = math.expm1(sharpness * min(excess, _EXCESS_CAP))
    return at_limit * grown / math.expm1(sharpness)


def mean_hazard(
    values: Sequence[float],
    durations: Sequence[float],
    threshold: float,
    limit: float,
    sharpness: float,
    failure_at_limit: float,
) -> float:
    """The hazard of a race made of laps like this one: its average over time."""
    total = sum(
        hazard(excess(value, threshold, limit), sharpness, failure_at_limit) * duration
        for value, duration in zip(values, durations)
    )
    return total / sum(durations)


def lap_damage(
    peak_excess: float, damage_span: float, min_power_factor: float
) -> DamageEffects:
    """Past the limit the engine loses power; damage_span further it is out."""
    severity = min(1.0, max(0.0, (peak_excess - 1.0) / damage_span))
    if severity == 1.0:
        return DamageEffects(min_power_factor, 1.0, True)
    return DamageEffects(1.0 - severity * (1.0 - min_power_factor), severity, False)
