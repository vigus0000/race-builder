"""Data passed between the vehicle models and the solvers."""

from typing import NamedTuple


class Condition(NamedTuple):
    """The road and the state of the car at one place."""

    curvature_1pm: float = 0.0
    bank_rad: float = 0.0
    grade: float = 0.0
    grip: float = 1.0  # road friction scale
    tyre_temp_front_C: float = 0.0
    tyre_temp_rear_C: float = 0.0
    engine_temp_C: float = 0.0
    brake_temp_C: float = 0.0
    ers_fraction: float = 1.0  # share of the electric power available
    power: float = 1.0  # damage factor
    wear_grip_front: float = 1.0  # what worn tyres keep of their grip
    wear_grip_rear: float = 1.0


class State(NamedTuple):
    """What the car does at a speed and a longitudinal acceleration."""

    ax_mps2: float
    fz_front_N: float
    fz_rear_N: float
    throttle: float
    brake: float
    gear: int
    rpm: float
    lateral_usage: float
    traction_limited: bool
    engine_power_W: float = 0.0  # combustion engine at full throttle
    friction_power_W: float = 0.0
    tyre_force_front_N: float = 0.0
    tyre_force_rear_N: float = 0.0
    brake_force_N: float = 0.0
    deploy_W: float = 0.0  # electric power wanted
    regen_W: float = 0.0
