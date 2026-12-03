"""Reliability, damage and retirement (docs/physics.md, reliability)."""

from typing import NamedTuple

from app.sim.calibration import Calibration


class DamageEffects(NamedTuple):
    power_factor: float
    grip_factor: float
    retirement_risk: float
    retired: bool


def _ramp(value: float, safe: float, fail: float) -> float:
    return min(1.0, max(0.0, (value - safe) / (fail - safe)))


def reliability_index(
    piston_speed_mps: float, engine_temp_max_C: float, calibration: Calibration
) -> float:
    c = calibration.value
    mechanical = _ramp(
        piston_speed_mps,
        c("reliability.piston_speed_safe_mps"),
        c("reliability.piston_speed_fail_mps"),
    )
    thermal = _ramp(
        engine_temp_max_C,
        c("reliability.engine_temp_safe_C"),
        c("reliability.engine_temp_fail_C"),
    )
    return max(0.0, 1.0 - mechanical - thermal)


def damage_effects(
    reliability_index: float,
    damage_below: float,
    retire_below: float,
    min_power_factor: float,
    min_grip_factor: float,
) -> DamageEffects:
    """Deterministic: the risk is a number, nothing is drawn at random."""
    retired = reliability_index < retire_below
    if reliability_index >= damage_below:
        severity = 0.0
    elif reliability_index <= retire_below:
        severity = 1.0
    else:
        severity = (damage_below - reliability_index) / (damage_below - retire_below)
    if severity == 1.0:
        return DamageEffects(min_power_factor, min_grip_factor, 1.0, retired)
    return DamageEffects(
        1.0 - severity * (1.0 - min_power_factor),
        1.0 - severity * (1.0 - min_grip_factor),
        severity,
        retired,
    )
