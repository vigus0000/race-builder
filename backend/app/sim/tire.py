"""Tyre forces (docs/physics.md, tyres)."""

import math


def magic_formula(slip: float, b: float, c: float, d: float, e: float) -> float:
    """Pacejka's Magic Formula without offsets."""
    x = b * slip
    return d * math.sin(c * math.atan(x - e * (x - math.atan(x))))


def peak_friction_force_N(
    fz_N: float,
    temp_C: float,
    mu_ref: float,
    load_sensitivity: float,
    fz_ref_N: float,
    temp_opt_C: float,
    temp_width_C: float,
) -> float:
    """The Magic Formula's D: it depends on the normal load and temperature."""
    if fz_N <= 0.0:
        return 0.0
    load = (fz_N / fz_ref_N) ** -load_sensitivity
    temperature = math.exp(-(((temp_C - temp_opt_C) / temp_width_C) ** 2))
    return mu_ref * fz_N * load * temperature


def slip_for_force(force: float, b: float, c: float, d: float, e: float) -> float:
    """The smallest slip angle that produces force, or the peak slip if too large."""
    low, high = 0.0, 1.0
    # Find the peak first so the search stays on the rising side.
    steps = 200
    peak_slip, peak = 0.0, 0.0
    for i in range(1, steps + 1):
        slip = high * i / steps
        value = magic_formula(slip, b, c, d, e)
        if value > peak:
            peak_slip, peak = slip, value
    if force >= peak:
        return peak_slip
    high = peak_slip
    for _ in range(60):
        middle = (low + high) / 2
        if magic_formula(middle, b, c, d, e) < force:
            low = middle
        else:
            high = middle
    return (low + high) / 2
