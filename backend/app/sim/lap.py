"""The timed lap of a closed track, driven after one warm-up lap.

Tyres start the warm-up lap at tire.start_temp_C and carry their temperature into
the timed lap. Engine, brakes and battery are in the steady state of repeating
the timed lap, and the warm-up lap uses the same values.

The lap stands for the middle of a stint, so the tyres are worn by half of it
(app.sim.wear). How long the stints are follows from how fast the tyres wear.
"""

import math
from typing import NamedTuple

from app.sim.constants import RACE_DISTANCE_M
from app.sim.model import Condition, State
from app.sim.path import Path
from app.sim.reliability import DamageEffects
from app.sim.solver import closed_profile
from app.sim.thermal import periodic_temperatures_C, temperature_step_C
from app.sim.vehicle import Vehicle
from app.sim.wear import fewest_stops, grip_factor, stint_m, tyre_life_m, wear_work_Jpm

_TEMP_TOLERANCE_K = 0.05
_GRIP_TOLERANCE = 1e-4
# Settled enough to tell whether the tyres cover the stint.
_STOPS_TEMP_TOLERANCE_K = 1.0
_STOPS_GRIP_TOLERANCE = 1e-3
_ERS_TOLERANCE = 1e-3
_MAX_ITERATIONS = 80
_RELAXATION = 1.0


class Temperatures(NamedTuple):
    """Node temperatures, one list per part, each of length n + 1."""

    tyre_front: list[float]
    tyre_rear: list[float]
    engine: list[float]
    disc_front: list[float]
    disc_rear: list[float]

    def brake(self, i: int) -> float:
        return max(self.disc_front[i], self.disc_rear[i])


class Lap(NamedTuple):
    speeds: list[float]  # n + 1
    times: list[float]  # n + 1
    states: list[State]  # n
    temperatures: Temperatures
    ers_soc: list[float]  # n + 1
    ers_limited: list[bool]  # n
    # How the thermal loop ended; a model without one takes a single pass.
    iterations: int = 1
    temperature_error_K: float = 0.0
    converged: bool = True
    # Front and rear; None for a model without tyre forces.
    tyre_life_m: tuple[float | None, float | None] = (None, None)
    pit_stops: int = 1


def _start_temperatures(vehicle: Vehicle, nodes: int) -> Temperatures:
    c = vehicle.calibration.value
    tyre = c("tire.start_temp_C")
    disc = c("brake.start_temp_C")
    engine = c("engine.start_temp_C")
    return Temperatures(*([value] * nodes for value in (tyre, tyre, engine, disc, disc)))


def _conditions(
    path: Path,
    damage: DamageEffects,
    temps: Temperatures,
    ers: list[float],
    wear_grip: tuple[float, float] = (1.0, 1.0),
) -> list[Condition]:
    return [
        Condition(
            curvature_1pm=path.curvature_1pm[i],
            bank_rad=path.bank_rad[i],
            grade=path.grade[i],
            grip=path.friction_scale[i],
            tyre_temp_front_C=temps.tyre_front[i],
            tyre_temp_rear_C=temps.tyre_rear[i],
            engine_temp_C=temps.engine[i],
            brake_temp_C=temps.brake(i),
            ers_fraction=ers[i],
            power=damage.power_factor,
            wear_grip_front=wear_grip[0],
            wear_grip_rear=wear_grip[1],
        )
        for i in range(len(ers))
    ]


def _drive(model, conditions: list[Condition], ds: list[float]):
    """Speeds, node times, segment durations and states for fixed conditions."""
    speeds = closed_profile(model, conditions, ds)
    speeds.append(speeds[0])
    times, durations, states = [0.0], [], []
    for i, condition in enumerate(conditions):
        v0, v1 = speeds[i], speeds[i + 1]
        durations.append(2 * ds[i] / (v0 + v1))
        times.append(times[-1] + durations[-1])
        states.append(model.state(v0, (v1 * v1 - v0 * v0) / (2 * ds[i]), condition))
    return speeds, times, durations, states


def _middle_speeds(speeds: list[float]) -> list[float]:
    return [(a + b) / 2 for a, b in zip(speeds, speeds[1:])]


def _tyres_over_lap(
    vehicle: Vehicle,
    speeds: list[float],
    durations: list[float],
    states: list[State],
    start: tuple[float, float],
) -> tuple[list[float], list[float]]:
    """Front and rear tyre temperatures along one lap that begins at start."""
    front, rear = [start[0]], [start[1]]
    for v, dt, state in zip(_middle_speeds(speeds), durations, states):
        conductance = vehicle.tyre_conductance_WpK(v)
        for temps, force, load in (
            (front, state.tyre_force_front_N, state.fz_front_N),
            (rear, state.tyre_force_rear_N, state.fz_rear_N),
        ):
            temps.append(
                temperature_step_C(
                    temps[-1],
                    vehicle.tyre_heat_W(force, load, v),
                    conductance,
                    vehicle.ambient_C,
                    vehicle.tyre_capacity_JpK,
                    dt,
                )
            )
    return front, rear


def _middle_states(
    model, speeds: list[float], conditions: list[Condition], ds: list[float]
) -> list[State]:
    """What the car does half way along each segment."""
    return [
        model.state((a + b) / 2, (b * b - a * a) / (2 * length), condition)
        for a, b, length, condition in zip(speeds, speeds[1:], ds, conditions)
    ]


def _repeating(
    vehicle: Vehicle,
    speeds: list[float],
    durations: list[float],
    states: list[State],
    middle_states: list[State],
) -> tuple[list[float], list[float], list[float]]:
    """Engine, front disc and rear disc temperatures of a lap that repeats.

    The engine heat is taken half way along each segment: at its start the car
    is slower than on average while accelerating, which a long segment shows.
    """
    middle = _middle_speeds(speeds)
    disc = [vehicle.disc_conductance_WpK(v) for v in middle]
    discs = [vehicle.disc_heats_W(state, v) for state, v in zip(states, middle)]

    def solve(heats, conductances, capacity):
        return periodic_temperatures_C(
            heats, conductances, durations, vehicle.ambient_C, capacity
        )

    return (
        solve(
            [vehicle.engine_heat_W(state) for state in middle_states],
            [vehicle.engine_conductance_WpK(v) for v in middle],
            vehicle.engine_capacity_JpK,
        ),
        solve([front for front, _ in discs], disc, vehicle.brake_capacity_JpK),
        solve([rear for _, rear in discs], disc, vehicle.brake_capacity_JpK),
    )


def _battery(vehicle: Vehicle, durations: list[float], states: list[State]):
    """Battery of a repeating lap: spend no more per lap than braking returns.

    Returns the available share of electric power per segment, the state of
    charge per node and whether the battery held the motor back.
    """
    n = len(states)
    capacity = vehicle.ers_capacity_J
    if capacity <= 0:
        return [0.0] * n, [0.0] * (n + 1), [False] * n

    wanted = sum(s.deploy_W * dt for s, dt in zip(states, durations))
    returned = sum(s.regen_W * dt for s, dt in zip(states, durations))
    share = 1.0 if wanted <= returned else returned / wanted

    charge = capacity
    for _ in range(2):  # the second pass starts where the first one ended
        fractions, soc, limited = [], [charge / capacity], []
        for state, dt in zip(states, durations):
            gain = state.regen_W * dt
            spend = share * state.deploy_W * dt
            used = min(spend, charge + gain)
            fraction = share * (used / spend if spend > 0 else 1.0)
            fractions.append(fraction)
            limited.append(state.deploy_W > 0 and fraction < 1 - 1e-6)
            charge = min(capacity, max(0.0, charge + gain - used))
            soc.append(charge / capacity)
    return fractions, soc, limited


def _tyre_lives_m(
    vehicle: Vehicle, states: list[State], temps: Temperatures, ds: list[float]
) -> tuple[float | None, float | None]:
    """How far the front and rear tyres go when driven like this lap."""
    margin, doubling = vehicle.wear_hot
    return tuple(
        tyre_life_m(
            vehicle.wear_capacity_J,
            wear_work_Jpm(
                forces,
                ds,
                [(a + b) / 2 for a, b in zip(nodes, nodes[1:])],
                vehicle.tyre["temp_opt_C"],
                margin,
                doubling,
            ),
        )
        for forces, nodes in (
            ([s.tyre_force_front_N for s in states], temps.tyre_front),
            ([s.tyre_force_rear_N for s in states], temps.tyre_rear),
        )
    )


def run_lap(vehicle: Vehicle, model, path: Path, damage: DamageEffects) -> Lap:
    n = len(path.curvature_1pm)
    temps = _start_temperatures(vehicle, n + 1)
    has_ers = vehicle.ers_capacity_J > 0
    ers = [1.0 if has_ers else 0.0] * n

    if not model.thermal:  # L1 keeps temperatures and battery fixed
        speeds, times, _, states = _drive(
            model, _conditions(path, damage, temps, ers), path.ds_m
        )
        charge = [1.0 if has_ers else 0.0] * (n + 1)
        return Lap(speeds, times, states, temps, charge, [False] * n)

    tyre_start = (temps.tyre_front[0], temps.tyre_rear[0])
    warm_up = [temps.tyre_front, temps.tyre_rear]
    weight, previous = _RELAXATION, math.inf
    wear_grip = (1.0, 1.0)
    stops = 1
    for iteration in range(1, _MAX_ITERATIONS + 1):
        # The warm-up lap, from the starting tyre temperature.
        conditions = _conditions(
            path,
            damage,
            temps._replace(tyre_front=warm_up[0], tyre_rear=warm_up[1]),
            ers,
            wear_grip,
        )
        speeds, _, durations, states = _drive(model, conditions, path.ds_m)
        new_warm_up = _tyres_over_lap(vehicle, speeds, durations, states, tyre_start)

        # The timed lap, starting where the warm-up lap ends.
        conditions = _conditions(path, damage, temps, ers, wear_grip)
        speeds, times, durations, states = _drive(model, conditions, path.ds_m)
        carried = (new_warm_up[0][-1], new_warm_up[1][-1])
        new = Temperatures(
            *_tyres_over_lap(vehicle, speeds, durations, states, carried),
            *_repeating(
                vehicle,
                speeds,
                durations,
                states,
                _middle_states(model, speeds, conditions, path.ds_m),
            ),
        )
        fractions, soc, limited = _battery(vehicle, durations, states)

        temp_error = max(
            abs(a - b)
            for new_part, old_part in zip((*new_warm_up, *new), (*warm_up, *temps))
            for a, b in zip(new_part, old_part)
        )
        ers_error = max(abs(a - b) for a, b in zip(fractions, ers))

        lives = _tyre_lives_m(vehicle, states, new, path.ds_m)
        stint = stint_m(RACE_DISTANCE_M, stops)
        worn = tuple(
            grip_factor(life, stint, vehicle.wear_grip_loss) for life in lives
        )
        grip_error = max(abs(a - b) for a, b in zip(worn, wear_grip))
        converged = (
            temp_error < _TEMP_TOLERANCE_K
            and ers_error < _ERS_TOLERANCE
            and grip_error < _GRIP_TOLERANCE
        )
        # Stops are only ever added: with fewer stops the tyres are more worn,
        # grip less and last longer, so one stop too few cannot become enough.
        if (
            temp_error < _STOPS_TEMP_TOLERANCE_K
            and grip_error < _STOPS_GRIP_TOLERANCE
        ):
            shortest = min((life for life in lives if life is not None), default=None)
            needed = fewest_stops(shortest, RACE_DISTANCE_M, vehicle.max_pit_stops)
            if needed > stops:
                stops += 1
                converged = False
        if converged:
            break

        # Relax towards the new values, more gently if the error stops falling.
        weight = weight * 0.6 if temp_error > previous else min(_RELAXATION, weight * 1.2)
        previous = temp_error

        def relax(old: list[float], target: list[float]) -> list[float]:
            return [a + weight * (b - a) for a, b in zip(old, target)]

        warm_up = [relax(old, target) for old, target in zip(warm_up, new_warm_up)]
        temps = Temperatures(*(relax(old, target) for old, target in zip(temps, new)))
        ers = relax(ers, fractions)
        wear_grip = tuple(relax(wear_grip, worn))

    return Lap(
        speeds,
        times,
        states,
        new,
        soc,
        limited,
        iteration,
        temp_error,
        converged,
        lives,
        stops,
    )
