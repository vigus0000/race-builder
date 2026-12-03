"""Engine power, friction and fuel use (docs/physics.md, engine)."""

import math

from app.schemas.car import CarSpec
from app.sim.calibration import Calibration


def stroke_m(displacement_m3: float, cylinders: int, bore_stroke_ratio: float) -> float:
    per_cylinder = displacement_m3 / cylinders
    return (4 * per_cylinder / (math.pi * bore_stroke_ratio**2)) ** (1 / 3)


def mean_piston_speed_mps(
    displacement_m3: float, cylinders: int, rpm: float, bore_stroke_ratio: float
) -> float:
    return 2 * stroke_m(displacement_m3, cylinders, bore_stroke_ratio) * rpm / 60


class Engine:
    """The combustion engine of one car."""

    def __init__(self, car: CarSpec, calibration: Calibration):
        c = calibration.value
        unit = car.power_unit
        extra_cylinders = unit.cylinders - 6
        self.displacement = unit.displacement_m3
        self.max_rpm = unit.max_rpm
        self.stroke = stroke_m(
            unit.displacement_m3, unit.cylinders, c("engine.bore_stroke_ratio")
        )
        self.imep = c("engine.imep_na_Pa") * unit.boost_ratio ** c(
            "engine.boost_exponent"
        )
        self.breathing_speed = c("engine.breathing_piston_speed_mps")
        self.breathing_width = c("engine.breathing_width_mps")
        self.breathing_floor = c("engine.breathing_floor")
        self.low_speed = c("engine.low_speed_piston_speed_mps")
        self.low_factor = c("engine.low_speed_factor")
        friction_scale = 1.0 + c("engine.friction_per_extra_cylinder") * extra_cylinders
        self.fmep_terms = tuple(
            friction_scale * c(key)
            for key in (
                "engine.fmep_constant_Pa",
                "engine.fmep_linear_Paspm",
                "engine.fmep_quadratic_Pas2pm2",
            )
        )
        base = (
            "engine.efficiency_turbo"
            if unit.aspiration == "turbo"
            else "engine.efficiency_na"
        )
        self.efficiency = c(base) * (
            1.0 - c("engine.efficiency_loss_per_extra_cylinder") * extra_cylinders
        )
        self.heating_value = c("fuel.lower_heating_value_Jpkg")
        self.reference_speed = c("fuel.reference_speed_mps")
        self.load_factor = c("fuel.load_factor")
        # Speed below which the clutch slips.
        self.launch_rpm = min(self.low_speed * 60 / (2 * self.stroke), self.max_rpm)

        steps = int((self.max_rpm - self.launch_rpm) / 50) + 1
        grid = [self.launch_rpm + 50 * i for i in range(steps)] + [self.max_rpm]
        self.peak_power_W = max(self.power_W(rpm) for rpm in grid)
        self.peak_torque_Nm = max(self.torque_Nm(rpm) for rpm in grid)

    def piston_speed_mps(self, rpm: float) -> float:
        return 2 * self.stroke * rpm / 60

    def _breathing(self, piston_speed: float) -> float:
        over = piston_speed - self.breathing_speed
        if over > 0:
            return max(self.breathing_floor, 1.0 - (over / self.breathing_width) ** 2)
        ramp = min(1.0, piston_speed / self.low_speed)
        return self.low_factor + (1.0 - self.low_factor) * ramp

    def _friction_mep(self, piston_speed: float) -> float:
        constant, linear, quadratic = self.fmep_terms
        return constant + linear * piston_speed + quadratic * piston_speed**2

    def torque_Nm(self, rpm: float) -> float:
        speed = self.piston_speed_mps(rpm)
        mep = self.imep * self._breathing(speed) - self._friction_mep(speed)
        return max(0.0, mep) * self.displacement / (4 * math.pi)

    def power_W(self, rpm: float) -> float:
        return self.torque_Nm(rpm) * rpm * 2 * math.pi / 60

    def friction_power_W(self, rpm: float) -> float:
        mep = self._friction_mep(self.piston_speed_mps(rpm))
        return mep * self.displacement * rpm / 120

    def fuel_mass_kg(self, distance_m: float) -> float:
        """Fuel for a distance. It depends on the engine, not on the track."""
        duration = distance_m / self.reference_speed
        work = duration * self.load_factor * self.peak_power_W
        return work / (self.efficiency * self.heating_value)
