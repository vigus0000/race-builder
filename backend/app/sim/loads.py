"""Axle loads (docs/physics.md, load transfer)."""

from app.sim.constants import G_MPS2


def axle_loads_N(
    mass_kg: float,
    wheelbase_m: float,
    weight_front_frac: float,
    cg_height_m: float,
    ax_mps2: float,
    downforce_front_N: float,
    downforce_rear_N: float,
) -> tuple[float, float]:
    """Front and rear normal load. Their sum is always weight plus downforce."""
    weight = mass_kg * G_MPS2
    transfer = mass_kg * ax_mps2 * cg_height_m / wheelbase_m
    front = weight * weight_front_frac + downforce_front_N - transfer
    rear = weight * (1.0 - weight_front_frac) + downforce_rear_N + transfer
    # A lifted axle carries nothing; the other one carries everything.
    if front < 0.0:
        return 0.0, front + rear
    if rear < 0.0:
        return front + rear, 0.0
    return front, rear
