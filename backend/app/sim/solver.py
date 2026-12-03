"""Speed along a path: forward and backward sweeps (docs/physics.md, solver).

A model provides limit_speed(condition), accelerate(v, condition) and
brake(v, condition). Segment i joins node i and node i + 1 and has its own length.
"""

import math
from collections.abc import Callable, Sequence

from app.sim.model import Condition

SPEED_TOLERANCE_MPS = 1e-4
MIN_RATE_MPS2 = 0.01
# A car without grip crawls; this keeps lap times finite.
MIN_SPEED_MPS = 1.0
_PROFILE_TOLERANCE_MPS = 1e-6
_MAX_SWEEPS = 12


def find_root(
    f: Callable[[float], float],
    low: float,
    high: float,
    f_low: float,
    f_high: float,
    tolerance: float = SPEED_TOLERANCE_MPS,
) -> float:
    """Illinois method. Returns the end that keeps the sign of f_low."""
    positive = f_low >= 0
    side = 0
    for _ in range(80):
        if high - low <= tolerance:
            break
        x = high - f_high * (high - low) / (f_high - f_low)
        if not low < x < high:
            x = (low + high) / 2
        value = f(x)
        if (value >= 0) == positive:
            low, f_low = x, value
            if side == -1:
                f_high /= 2
            side = -1
        else:
            high, f_high = x, value
            if side == 1:
                f_low /= 2
            side = 1
    return low


def _forward(model, v0: float, condition: Condition, ds: float) -> float:
    """Fastest speed one segment later.

    The acceleration can change sign steeply: near the speed where it is zero in
    a corner, and at a rev limit when the next gear cannot hold that speed. A
    step is never allowed to cross such a speed.
    """

    def rate(v: float) -> float:
        return model.accelerate(v, condition)

    a0 = rate(v0)
    middle = math.sqrt(max(v0 * v0 + a0 * ds, 0.0))
    a_middle = rate(middle)
    v1 = math.sqrt(max(v0 * v0 + 2 * ds * a_middle, 0.0))
    if a0 == 0.0:
        return v1
    if a_middle * a0 < 0:
        end, a_end = middle, a_middle
    else:
        end, a_end = v1, rate(v1)
        if a_end * a0 >= 0:
            return v1
    if end > v0:
        return find_root(rate, v0, end, a0, a_end)
    return find_root(rate, end, v0, a_end, a0)


def _backward(model, v1: float, condition: Condition, ds: float) -> float:
    """Fastest speed one segment earlier that can still brake to v1."""
    d1 = model.brake(v1, condition)
    middle = math.sqrt(max(v1 * v1 + d1 * ds, 0.0))
    return math.sqrt(max(v1 * v1 + 2 * ds * model.brake(middle, condition), 0.0))


def closed_profile(
    model, conditions: Sequence[Condition], ds: Sequence[float]
) -> list[float]:
    """Speed at each of the n nodes of a lap that repeats."""
    n = len(conditions)
    limits = [max(model.limit_speed(c), MIN_SPEED_MPS) for c in conditions]
    # A node must satisfy the segment on either side of it.
    speeds = [min(limits[i - 1], limits[i]) for i in range(n)]
    start = min(range(n), key=speeds.__getitem__)

    for _ in range(_MAX_SWEEPS):
        changed = False
        for k in range(n):
            i = (start + k) % n
            j = (i + 1) % n
            reachable = max(
                _forward(model, speeds[i], conditions[i], ds[i]), MIN_SPEED_MPS
            )
            if reachable < speeds[j] - _PROFILE_TOLERANCE_MPS:
                speeds[j] = reachable
                changed = True
        for k in range(n):
            j = (start - k) % n
            i = (j - 1) % n
            allowed = max(
                _backward(model, speeds[j], conditions[i], ds[i]), MIN_SPEED_MPS
            )
            if allowed < speeds[i] - _PROFILE_TOLERANCE_MPS:
                speeds[i] = allowed
                changed = True
        if not changed:
            break
    return speeds


def straight_step(
    rate: Callable[[float], float],
    v: float,
    v_end: float,
    ds: float,
    braking: bool,
    v_limit: float = math.inf,
    first: bool = False,
) -> tuple[float, float, float, bool] | None:
    """One midpoint step towards v_end: (distance, speed, ax, reached).

    rate is the acceleration, or the deceleration when braking. Returns None when
    the speed can no longer change, except for the first step.
    """
    sign = -1.0 if braking else 1.0
    target = v_end if braking else min(v_end, v_limit)
    r0 = rate(v)
    if not first and (r0 < MIN_RATE_MPS2 or (not braking and v >= target)):
        return None
    middle = math.sqrt(max(v * v + sign * r0 * ds, 0.0))
    r = rate(middle if braking else min(middle, v_limit))
    if r < MIN_RATE_MPS2 and not first:
        return None
    squared = v * v + sign * 2 * ds * r
    reached = squared <= target**2 if braking else squared >= target**2
    if reached and r != 0.0:
        distance = (target**2 - v * v) / (sign * 2 * r)
        if distance > 1e-9:
            return distance, target, sign * r, True
    return ds, math.sqrt(max(squared, 0.0)), sign * r, False
