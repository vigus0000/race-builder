"""Gearbox: torque curve times ratio times efficiency (docs/physics.md)."""

import math
from typing import NamedTuple

from app.schemas.car import CarSpec
from app.sim.calibration import Calibration
from app.sim.engine import Engine


def engine_rpm(v_mps: float, total_ratio: float, rolling_radius_m: float) -> float:
    return v_mps / (2 * math.pi * rolling_radius_m) * total_ratio * 60


def wheel_force_N(
    torque_Nm: float, total_ratio: float, efficiency: float, rolling_radius_m: float
) -> float:
    return torque_Nm * total_ratio * efficiency / rolling_radius_m


class Drive(NamedTuple):
    force_N: float
    gear: int  # 1 based
    rpm: float
    engine_power_W: float  # combustion engine output at full throttle
    electric_power_W: float


class Drivetrain:
    def __init__(self, car: CarSpec, calibration: Calibration, engine: Engine):
        self.engine = engine
        self.ratios = list(car.power_unit.gear_ratios)
        self.radius = car.tires.rolling_radius_m
        self.efficiency = calibration.value("drivetrain.efficiency")
        self.ers_power = car.power_unit.ers_power_W

    def full_throttle(
        self, v_mps: float, power_factor: float, ers_fraction: float
    ) -> Drive:
        """The gear with the most force at this speed. The driver is ideal."""
        engine = self.engine
        electric_available = self.ers_power * ers_fraction * power_factor
        best = None
        for gear, ratio in enumerate(self.ratios, 1):
            rpm = engine_rpm(v_mps, ratio, self.radius)
            if rpm > engine.max_rpm * (1 + 1e-9):
                continue
            effective = max(rpm, engine.launch_rpm)
            torque = engine.torque_Nm(effective) * power_factor
            force = wheel_force_N(torque, ratio, self.efficiency, self.radius)
            # The motor adds power; below the clutch speed it acts like torque.
            launch_speed = (
                engine.launch_rpm / (ratio * 60) * 2 * math.pi * self.radius
            )
            force += electric_available * self.efficiency / max(v_mps, launch_speed)
            if best is None or force > best.force_N:
                best = Drive(
                    force,
                    gear,
                    effective,
                    engine.power_W(effective) * power_factor,
                    electric_available,
                )
        if best is None:  # past the rev limit in top gear
            return Drive(0.0, len(self.ratios), engine.max_rpm, 0.0, 0.0)
        return best
