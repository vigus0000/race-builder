"""L2: single track model with two axles (docs/physics.md, single track)."""

import math
from typing import NamedTuple

from app.sim.constants import G_MPS2, V_CAP_MPS
from app.sim.loads import axle_loads_N
from app.sim.model import Condition, State
from app.sim.solver import find_root
from app.sim.tire import peak_friction_force_N, slip_for_force
from app.sim.vehicle import Vehicle

_ACCEL_TOLERANCE_MPS2 = 1e-4


class _Road(NamedTuple):
    """Quantities that depend on speed and place, not on acceleration."""

    factor: float  # normal gravity relative to a flat straight
    downforce_front: float
    downforce_rear: float
    drag: float
    gravity_along: float
    lateral_accel: float
    required_front: float
    required_rear: float


class _Axles(NamedTuple):
    load_front: float
    load_rear: float
    capacity_front: float
    capacity_rear: float


def _remaining(capacity: float, used: float) -> float:
    """Longitudinal force left inside the friction circle."""
    return math.sqrt(max(capacity * capacity - used * used, 0.0))


class SingleTrack:
    thermal = True

    def __init__(self, vehicle: Vehicle):
        self.vehicle = vehicle
        car = vehicle.car
        self.wheelbase = car.chassis.wheelbase_m
        self.track_front = car.chassis.track_front_m
        self.track_rear = car.chassis.track_rear_m
        self.bias = car.brakes.bias_front
        drivetrain = vehicle.drivetrain
        self.gearing_limit_mps = (
            vehicle.engine.max_rpm
            / (drivetrain.ratios[-1] * 60)
            * 2
            * math.pi
            * drivetrain.radius
        )

    def aero_forces(self, v: float) -> tuple[float, float, float]:
        return self.vehicle.aero.forces_N(v)

    def _road(self, v: float, condition: Condition) -> _Road:
        mass = self.vehicle.mass_kg
        kappa = abs(condition.curvature_1pm)
        slope = math.atan(condition.grade)
        bank = condition.bank_rad if kappa else 0.0
        factor = math.cos(slope) * math.cos(bank) + v * v * kappa * math.sin(bank) / G_MPS2
        lateral = 0.0
        if kappa:
            lateral = abs(v * v * kappa * math.cos(bank) - G_MPS2 * math.sin(bank))
        front, rear, drag = self.aero_forces(v)
        return _Road(
            factor,
            front,
            rear,
            drag,
            mass * G_MPS2 * math.sin(slope),
            lateral,
            mass * lateral * self.vehicle.front_frac,
            mass * lateral * (1 - self.vehicle.front_frac),
        )

    def _capacity(
        self, load: float, transfer: float, temp: float, grip: float
    ) -> float:
        """Two tyres sharing an axle load unevenly in a corner."""
        shift = min(transfer, load / 2)
        tyre = self.vehicle.tyre
        outer = peak_friction_force_N(load / 2 + shift, temp, **tyre)
        inner = peak_friction_force_N(load / 2 - shift, temp, **tyre)
        return (outer + inner) * grip

    def _axles(self, road: _Road, ax: float, condition: Condition) -> _Axles:
        vehicle = self.vehicle
        front, rear = axle_loads_N(
            vehicle.mass_kg * road.factor,
            self.wheelbase,
            vehicle.front_frac,
            vehicle.cg_height_m,
            ax / road.factor,
            road.downforce_front,
            road.downforce_rear,
        )
        moment = vehicle.mass_kg * road.lateral_accel * vehicle.cg_height_m
        return _Axles(
            front,
            rear,
            self._capacity(
                front,
                moment * vehicle.roll_share_front / self.track_front,
                condition.tyre_temp_front_C,
                condition.grip * condition.wear_grip_front,
            ),
            self._capacity(
                rear,
                moment * (1 - vehicle.roll_share_front) / self.track_rear,
                condition.tyre_temp_rear_C,
                condition.grip * condition.wear_grip_rear,
            ),
        )

    def _resistance(self, road: _Road, axles: _Axles) -> float:
        rolling = self.vehicle.rolling_resistance * (axles.load_front + axles.load_rear)
        return road.drag + rolling + road.gravity_along

    def _power_factor(self, condition: Condition) -> float:
        return condition.power * self.vehicle.derate_factor(condition.engine_temp_C)

    def limit_speed(self, condition: Condition) -> float:
        """Speed at which the first axle runs out of lateral grip."""
        top = min(V_CAP_MPS, self.gearing_limit_mps)
        if not condition.curvature_1pm:
            return top

        def margin(v: float) -> float:
            road = self._road(v, condition)
            axles = self._axles(road, 0.0, condition)
            return min(
                axles.capacity_front - road.required_front,
                axles.capacity_rear - road.required_rear,
            )

        at_top = margin(top)
        if at_top >= 0:
            return top
        # Search a fixed range, so that the gearing does not move a corner
        # speed by the tolerance of the search.
        high, at_high = V_CAP_MPS, margin(V_CAP_MPS)
        if at_high >= 0:
            high, at_high = top, at_top
        return min(top, find_root(margin, 0.0, high, margin(0.0), at_high))

    def accelerate(self, v: float, condition: Condition) -> float:
        mass = self.vehicle.mass_kg
        road = self._road(v, condition)
        drive = self.vehicle.drivetrain.full_throttle(
            v, self._power_factor(condition), condition.ers_fraction
        )
        static = self._axles(road, 0.0, condition)
        if static.capacity_front < road.required_front:
            return -self._resistance(road, static) / mass

        # Rear wheel drive: load transfer under acceleration helps the rear.
        ax = 0.0
        axles = static
        for _ in range(20):
            force = min(drive.force_N, _remaining(axles.capacity_rear, road.required_rear))
            new = (force - self._resistance(road, axles)) / mass
            done = abs(new - ax) < _ACCEL_TOLERANCE_MPS2
            ax = new
            if done:
                break
            axles = self._axles(road, ax, condition)

        # The front must still hold the corner after losing load.
        if ax > 0:
            front = self._axles(road, ax, condition).capacity_front
            if front < road.required_front:
                share = (static.capacity_front - road.required_front) / (
                    static.capacity_front - front
                )
                ax *= share
        return ax

    def _braking(self, v: float, condition: Condition) -> tuple[float, float]:
        """(deceleration, brake force) with both consistent with load transfer."""
        mass = self.vehicle.mass_kg
        road = self._road(v, condition)
        hardware = self.vehicle.brake_force_max_N * self.vehicle.brake_fade_factor(
            condition.brake_temp_C
        )

        def evaluate(decel: float) -> tuple[float, float]:
            axles = self._axles(road, -decel, condition)
            force = min(
                _remaining(axles.capacity_front, road.required_front) / self.bias,
                _remaining(axles.capacity_rear, road.required_rear) / (1 - self.bias),
                hardware,
            )
            return (force + self._resistance(road, axles)) / mass, force

        def excess(decel: float) -> float:
            return evaluate(decel)[0] - decel

        at_zero = excess(0.0)
        if at_zero <= 0:
            return evaluate(0.0)
        high = at_zero + 1.0
        at_high = excess(high)
        while at_high > 0:
            high *= 2
            at_high = excess(high)
        decel = find_root(excess, 0.0, high, at_zero, at_high, _ACCEL_TOLERANCE_MPS2)
        return decel, evaluate(decel)[1]

    def brake(self, v: float, condition: Condition) -> float:
        return self._braking(v, condition)[0]

    def state(self, v: float, ax: float, condition: Condition) -> State:
        vehicle = self.vehicle
        road = self._road(v, condition)
        axles = self._axles(road, ax, condition)
        factor = self._power_factor(condition)
        drive = vehicle.drivetrain.full_throttle(v, factor, condition.ers_fraction)
        wanted = vehicle.mass_kg * ax + self._resistance(road, axles)

        throttle = brake = drive_force = brake_force = 0.0
        traction_limited = False
        if wanted > 0:
            drive_force = wanted
            throttle = min(1.0, wanted / drive.force_N) if drive.force_N > 0 else 1.0
            available = _remaining(axles.capacity_rear, road.required_rear)
            traction_limited = (
                ax > 0 and available < drive.force_N and wanted >= 0.999 * available
            )
        elif wanted < 0:
            brake_force = -wanted
            limit = self._braking(v, condition)[1]
            brake = min(1.0, brake_force / limit) if limit > 0 else 1.0

        usage = 0.0
        for required, capacity in (
            (road.required_front, axles.capacity_front),
            (road.required_rear, axles.capacity_rear),
        ):
            if required > 0:
                usage = max(usage, min(1.0, required / capacity) if capacity > 0 else 1.0)

        has_ers = vehicle.ers_capacity_J > 0
        regen = 0.0
        if has_ers:
            regen = min(
                brake_force * (1 - self.bias) * v * vehicle.regen_efficiency,
                vehicle.ers_power_W,
            )
        return State(
            ax_mps2=ax,
            fz_front_N=axles.load_front,
            fz_rear_N=axles.load_rear,
            throttle=throttle,
            brake=brake,
            gear=drive.gear,
            rpm=drive.rpm,
            lateral_usage=usage,
            traction_limited=traction_limited,
            engine_power_W=drive.engine_power_W,
            friction_power_W=vehicle.engine.friction_power_W(drive.rpm),
            tyre_force_front_N=math.hypot(
                brake_force * self.bias,
                min(road.required_front, axles.capacity_front),
            ),
            tyre_force_rear_N=math.hypot(
                drive_force + brake_force * (1 - self.bias),
                min(road.required_rear, axles.capacity_rear),
            ),
            brake_force_N=brake_force,
            deploy_W=throttle * vehicle.ers_power_W * factor if has_ers else 0.0,
            regen_W=regen,
        )

    def slip_difference_rad(self, v: float, condition: Condition) -> float:
        """Front minus rear slip angle in a steady corner."""
        road = self._road(v, condition)
        axles = self._axles(road, 0.0, condition)
        b, c, e = self.vehicle.mf_lateral
        slips = [
            slip_for_force(required / capacity, b, c, 1.0, e)
            for required, capacity in (
                (road.required_front, axles.capacity_front),
                (road.required_rear, axles.capacity_rear),
            )
        ]
        return slips[0] - slips[1]
