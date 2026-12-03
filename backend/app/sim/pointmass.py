"""L1: a point mass with constant grip, aero coefficients and power."""

import math
from collections.abc import Callable
from typing import NamedTuple

from app.sim.constants import G_MPS2, V_CAP_MPS
from app.sim.loads import axle_loads_N
from app.sim.model import Condition, State
from app.sim.solver import closed_profile, straight_step

_MAX_DISTANCE_M = 20_000.0


class PointMass(NamedTuple):
    mass_kg: float
    mu: float
    cl_a_m2: float
    cd_a_m2: float
    power_W: float
    air_density_kgpm3: float
    rolling_resistance: float


class PointMassModel:
    """The point mass as a model for the solvers.

    The axle geometry only splits the normal load for output; it does not change
    the motion.
    """

    gearing_limit_mps = math.inf
    thermal = False

    def __init__(
        self,
        point: PointMass,
        weight_front_frac: float = 0.5,
        cg_height_m: float = 0.0,
        wheelbase_m: float = 1.0,
        aero_front_frac: float = 0.5,
        brake_force_max_N: float = math.inf,
        derate: Callable[[float], float] = lambda temp: 1.0,
    ):
        self.point = point
        self.front_frac = weight_front_frac
        self.cg_height = cg_height_m
        self.wheelbase = wheelbase_m
        self.aero_front = aero_front_frac
        self.brake_force_max = brake_force_max_N
        self.derate = derate

    def aero_forces(self, v: float) -> tuple[float, float, float]:
        q = 0.5 * self.point.air_density_kgpm3 * v * v
        downforce = q * self.point.cl_a_m2
        return (
            downforce * self.aero_front,
            downforce * (1 - self.aero_front),
            q * self.point.cd_a_m2,
        )

    def _forces(self, v: float, condition: Condition):
        """Gravity factor, total normal load, lateral demand, grip and resistance."""
        point = self.point
        kappa = abs(condition.curvature_1pm)
        slope = math.atan(condition.grade)
        bank = condition.bank_rad if kappa else 0.0
        factor = math.cos(slope) * math.cos(bank) + v * v * kappa * math.sin(bank) / G_MPS2
        front, rear, drag = self.aero_forces(v)
        normal = point.mass_kg * G_MPS2 * factor + front + rear
        lateral = 0.0
        if kappa:
            lateral = point.mass_kg * abs(
                v * v * kappa * math.cos(bank) - G_MPS2 * math.sin(bank)
            )
        grip = point.mu * condition.grip * normal
        resistance = (
            drag
            + point.rolling_resistance * normal
            + point.mass_kg * G_MPS2 * math.sin(slope)
        )
        return factor, normal, lateral, grip, resistance

    def limit_speed(self, condition: Condition) -> float:
        kappa = abs(condition.curvature_1pm)
        if not kappa:
            return V_CAP_MPS
        point = self.point
        mu = point.mu * condition.grip
        slope = math.atan(condition.grade)
        bank = condition.bank_rad
        per_v2 = point.mass_kg * kappa * (
            math.cos(bank) - mu * math.sin(bank)
        ) - mu * 0.5 * point.air_density_kgpm3 * point.cl_a_m2
        if per_v2 <= 0:
            return V_CAP_MPS
        static = point.mass_kg * G_MPS2 * (
            mu * math.cos(slope) * math.cos(bank) + math.sin(bank)
        )
        return min(math.sqrt(max(static, 0.0) / per_v2), V_CAP_MPS)

    def _drive_N(self, v: float, condition: Condition) -> float:
        power = self.point.power_W * condition.power * self.derate(condition.engine_temp_C)
        return power / max(v, 1e-3)

    def _available_N(self, grip: float, lateral: float) -> float:
        return math.sqrt(max(grip * grip - lateral * lateral, 0.0))

    def accelerate(self, v: float, condition: Condition) -> float:
        _, _, lateral, grip, resistance = self._forces(v, condition)
        force = min(self._drive_N(v, condition), self._available_N(grip, lateral))
        return (force - resistance) / self.point.mass_kg

    def _brake_limit_N(self, grip: float, lateral: float) -> float:
        return min(self._available_N(grip, lateral), self.brake_force_max)

    def brake(self, v: float, condition: Condition) -> float:
        _, _, lateral, grip, resistance = self._forces(v, condition)
        return (self._brake_limit_N(grip, lateral) + resistance) / self.point.mass_kg

    def state(self, v: float, ax: float, condition: Condition) -> State:
        factor, _, lateral, grip, resistance = self._forces(v, condition)
        front_df, rear_df, _ = self.aero_forces(v)
        mass = self.point.mass_kg
        front, rear = axle_loads_N(
            mass * factor,
            self.wheelbase,
            self.front_frac,
            self.cg_height,
            ax / factor,
            front_df,
            rear_df,
        )
        wanted = mass * ax + resistance
        throttle = brake = 0.0
        traction_limited = False
        if wanted > 0:
            drive = self._drive_N(v, condition)
            throttle = min(1.0, wanted / drive) if drive > 0 else 1.0
            available = self._available_N(grip, lateral)
            traction_limited = ax > 0 and available < drive and wanted >= 0.999 * available
        elif wanted < 0:
            limit = self._brake_limit_N(grip, lateral)
            brake = min(1.0, -wanted / limit) if limit > 0 else 1.0
        usage = min(1.0, lateral / grip) if grip > 0 else float(lateral > 0)
        return State(
            ax_mps2=ax,
            fz_front_N=front,
            fz_rear_N=rear,
            throttle=throttle,
            brake=brake,
            gear=0,
            rpm=0.0,
            lateral_usage=usage,
            traction_limited=traction_limited,
        )


class StraightRun(NamedTuple):
    distance_m: float
    duration_s: float
    v_end_mps: float


def simulate_straight(
    vehicle: PointMass, v_start: float, v_end: float, ds_m: float
) -> StraightRun:
    """Accelerate or brake on a flat straight from v_start towards v_end."""
    model = PointMassModel(vehicle)
    braking = v_end < v_start
    condition = Condition()

    def rate(v: float) -> float:
        if braking:
            return model.brake(v, condition)
        return model.accelerate(v, condition)

    distance = duration = 0.0
    v = v_start
    first = True
    while distance < _MAX_DISTANCE_M:
        step = straight_step(rate, v, v_end, ds_m, braking, first=first)
        if step is None:
            break
        length, v_next, _, reached = step
        distance += length
        duration += 2 * length / (v + v_next)
        v, first = v_next, False
        if reached:
            break
    return StraightRun(distance, duration, v)


def speed_profile(
    vehicle: PointMass, curvature_1pm: list[float], ds_m: float, closed: bool
) -> list[float]:
    """Fastest speed at every node of a flat lap. The last node repeats the first."""
    if not closed:
        raise ValueError("only closed paths are supported")
    model = PointMassModel(vehicle)
    conditions = [Condition(curvature_1pm=kappa) for kappa in curvature_1pm]
    speeds = closed_profile(model, conditions, [ds_m] * len(conditions))
    return speeds + speeds[:1]
