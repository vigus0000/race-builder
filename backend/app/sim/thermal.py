"""Lumped thermal models (docs/physics.md, heat)."""

import math
from collections.abc import Sequence


def temperature_step_C(
    temp_C: float,
    heat_W: float,
    conductance_WpK: float,
    ambient_C: float,
    capacity_JpK: float,
    dt_s: float,
) -> float:
    """Exact solution of C dT/dt = heat - conductance (T - ambient) over dt."""
    steady = ambient_C + heat_W / conductance_WpK
    return steady + (temp_C - steady) * math.exp(-dt_s * conductance_WpK / capacity_JpK)


def power_derate_factor(
    temp_C: float, limit_C: float, slope_per_K: float, floor: float
) -> float:
    return max(floor, 1.0 - slope_per_K * max(0.0, temp_C - limit_C))


def periodic_temperatures_C(
    heats_W: Sequence[float],
    conductances_WpK: Sequence[float],
    durations_s: Sequence[float],
    ambient_C: float,
    capacity_JpK: float,
) -> list[float]:
    """Node temperatures of a lap that repeats forever: the end equals the start.

    The equation is linear in temperature, so T_end = T_end(0) + k T_start.
    """

    def integrate(start: float) -> list[float]:
        temps = [start]
        for heat, conductance, dt in zip(heats_W, conductances_WpK, durations_s):
            temps.append(
                temperature_step_C(
                    temps[-1], heat, conductance, ambient_C, capacity_JpK, dt
                )
            )
        return temps

    exponent = sum(
        dt * conductance / capacity_JpK
        for conductance, dt in zip(conductances_WpK, durations_s)
    )
    start = integrate(0.0)[-1] / -math.expm1(-exponent)
    return integrate(start)
