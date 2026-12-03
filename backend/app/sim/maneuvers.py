"""Straight line and constant radius tests. The car starts warmed up."""

import math
from typing import NamedTuple

from app.sim.constants import G_MPS2, NEUTRAL_GRADIENT_DEG_PER_G
from app.sim.model import Condition
from app.sim.samples import Recorder
from app.sim.solver import find_root, straight_step
from app.sim.thermal import temperature_step_C
from app.sim.vehicle import Vehicle

_ACCEL_STEP_M = 1.0
_BRAKE_STEP_M = 0.5
_MAX_DISTANCE_M = 20_000.0
_CIRCLE_SAMPLES = 73
_SCAN_STEP_MPS = 0.5


class _Heat(NamedTuple):
    tyre_front: float
    tyre_rear: float
    engine: float
    disc_front: float
    disc_rear: float


def _start(vehicle: Vehicle) -> _Heat:
    c = vehicle.calibration.value
    tyre = c("tire.start_temp_C")
    disc = c("brake.start_temp_C")
    return _Heat(tyre, tyre, c("engine.start_temp_C"), disc, disc)


def _condition(temps: _Heat, ers: float, curvature: float = 0.0) -> Condition:
    return Condition(
        curvature_1pm=curvature,
        tyre_temp_front_C=temps.tyre_front,
        tyre_temp_rear_C=temps.tyre_rear,
        engine_temp_C=temps.engine,
        brake_temp_C=max(temps.disc_front, temps.disc_rear),
        ers_fraction=ers,
    )


def _warm(vehicle: Vehicle, temps: _Heat, state, v: float, dt: float) -> _Heat:
    front, rear = vehicle.disc_heats_W(state, v)

    def step(temp, heat, conductance, capacity):
        return temperature_step_C(
            temp, heat, conductance, vehicle.ambient_C, capacity, dt
        )

    tyre = vehicle.tyre_conductance_WpK(v)
    disc = vehicle.disc_conductance_WpK(v)
    return _Heat(
        step(
            temps.tyre_front,
            vehicle.tyre_heat_W(state.tyre_force_front_N, state.fz_front_N, v),
            tyre,
            vehicle.tyre_capacity_JpK,
        ),
        step(
            temps.tyre_rear,
            vehicle.tyre_heat_W(state.tyre_force_rear_N, state.fz_rear_N, v),
            tyre,
            vehicle.tyre_capacity_JpK,
        ),
        step(
            temps.engine,
            vehicle.engine_heat_W(state),
            vehicle.engine_conductance_WpK(v),
            vehicle.engine_capacity_JpK,
        ),
        step(temps.disc_front, front, disc, vehicle.brake_capacity_JpK),
        step(temps.disc_rear, rear, disc, vehicle.brake_capacity_JpK),
    )


class Straight(NamedTuple):
    recorder: Recorder
    duration_s: float
    distance_m: float
    v_end_mps: float


def run_straight(
    vehicle: Vehicle, model, v_start: float, v_end: float, braking: bool
) -> Straight:
    recorder = Recorder(vehicle)
    temps = _start(vehicle)
    capacity = vehicle.ers_capacity_J
    charge = capacity
    s = t = 0.0
    v = v_start
    ax = 0.0
    limited = False
    ds = _BRAKE_STEP_M if braking else _ACCEL_STEP_M
    first = True

    def record(condition, state) -> None:
        if braking:
            state = state._replace(throttle=0.0)
        recorder.add(
            s,
            t,
            s,
            0.0,
            v,
            0.0,
            state,
            temps.tyre_front,
            temps.tyre_rear,
            temps.engine,
            condition.brake_temp_C,
            charge / capacity if capacity > 0 else 0.0,
            limited,
        )

    while s < _MAX_DISTANCE_M:
        ers = 1.0 if capacity > 0 and charge > 0 else 0.0
        condition = _condition(temps, ers)

        def rate(speed: float) -> float:
            if braking:
                return model.brake(speed, condition)
            return model.accelerate(speed, condition)

        step = straight_step(
            rate, v, v_end, ds, braking, model.gearing_limit_mps, first
        )
        if step is None:
            break
        length, v_next, ax, reached = step
        state = model.state(v, ax, condition)
        if braking:
            state = state._replace(throttle=0.0, deploy_W=0.0)
        limited = capacity > 0 and charge <= 0 and state.throttle > 0
        record(condition, state)

        dt = 2 * length / (v + v_next)
        if model.thermal:
            temps = _warm(vehicle, temps, state, (v + v_next) / 2, dt)
            if capacity > 0:
                charge += (state.regen_W - state.deploy_W) * dt
                charge = min(capacity, max(0.0, charge))
        s, t, v, first = s + length, t + dt, v_next, False
        if reached:
            break

    condition = _condition(temps, 1.0 if capacity > 0 and charge > 0 else 0.0)
    record(condition, model.state(v, ax, condition))
    return Straight(recorder, t, s, v)


class Corner(NamedTuple):
    recorder: Recorder
    v_max_mps: float
    ay_max_g: float
    balance: str
    gradient_deg_per_g: float


def _steady_speed(model, condition: Condition) -> float:
    """Highest speed the car can hold around the circle."""

    def rate(v: float) -> float:
        return model.accelerate(v, condition)

    high = model.limit_speed(condition)
    at_high = rate(high)
    if at_high >= -1e-6:
        return high
    # Gear changes make the curve uneven, so look downwards for the first crossing.
    low = high
    while low > _SCAN_STEP_MPS:
        low -= _SCAN_STEP_MPS
        at_low = rate(low)
        if at_low >= 0:
            return find_root(rate, low, high, at_low, at_high)
        high, at_high = low, at_low
    return low


def _understeer_gradient(model, condition: Condition, radius: float, v: float) -> float:
    if not model.thermal:  # a point mass has no axles to compare
        return 0.0
    speeds = (0.5 * v, 0.9 * v)
    slips = [model.slip_difference_rad(speed, condition) for speed in speeds]
    lateral = [speed * speed / radius / G_MPS2 for speed in speeds]
    return math.degrees(slips[1] - slips[0]) / (lateral[1] - lateral[0])


def run_corner(vehicle: Vehicle, model, radius: float) -> Corner:
    temps = _start(vehicle)
    has_ers = vehicle.ers_capacity_J > 0
    condition = _condition(temps, 1.0 if has_ers else 0.0, 1.0 / radius)
    v = _steady_speed(model, condition)
    state = model.state(v, 0.0, condition)
    lateral = v * v / radius

    recorder = Recorder(vehicle)
    for i in range(_CIRCLE_SAMPLES):
        angle = 2 * math.pi * i / (_CIRCLE_SAMPLES - 1)
        s = radius * angle
        recorder.add(
            s,
            s / v,
            radius * math.sin(angle),
            radius * (1 - math.cos(angle)),
            v,
            lateral,
            state,
            temps.tyre_front,
            temps.tyre_rear,
            temps.engine,
            condition.brake_temp_C,
            1.0 if has_ers else 0.0,
        )

    gradient = _understeer_gradient(model, condition, radius, v)
    if abs(gradient) < NEUTRAL_GRADIENT_DEG_PER_G:
        balance = "neutral"
    else:
        balance = "understeer" if gradient > 0 else "oversteer"
    return Corner(recorder, v, lateral / G_MPS2, balance, gradient)
