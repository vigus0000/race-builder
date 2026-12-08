"""simulate(): the entry point of the physics core."""

import math
from dataclasses import dataclass

from app.schemas.car import CarSpec
from app.schemas.hashing import spec_hash
from app.schemas.result import (
    CarSummary,
    CornerResult,
    LapResult,
    ReliabilityParts,
    StraightResult,
    Warning,
    WindResult,
)
from app.schemas.track import Track
from app.sim.calibration import Calibration
from app.sim.constants import (
    FAST_CURVATURE_TOLERANCE_1PM,
    FAST_SEGMENT_M,
    MODEL_SEMVER,
    RACE_DISTANCE_M,
    REF_SPEED_MPS,
    V_300KPH_MPS,
)
from app.sim.engine import mean_piston_speed_mps
from app.sim.lap import Lap, run_lap
from app.sim.maneuvers import run_corner, run_straight
from app.sim.path import Path, coarse_path, full_path
from app.sim.pointmass import PointMass, PointMassModel
from app.sim.reliability import INTACT, excess, lap_damage, mean_hazard
from app.sim.samples import Recorder
from app.sim.singletrack import SingleTrack
from app.sim.vehicle import Vehicle
from app.sim.wear import stint_m, tyre_reliability

@dataclass(frozen=True)
class LapTest:
    track: Track
    fuel_mode: str = "race"


@dataclass(frozen=True)
class StraightTest:
    mode: str = "accel"
    v_start_mps: float | None = None
    v_end_mps: float | None = None
    fuel_mode: str = "race"


@dataclass(frozen=True)
class CornerTest:
    radius_m: float = 100.0
    fuel_mode: str = "race"


@dataclass(frozen=True)
class WindTest:
    speeds_mps: tuple[float, ...] = tuple(float(v) for v in range(20, 101, 10))
    fuel_mode: str = "race"


def _point_mass_model(vehicle: Vehicle) -> PointMassModel:
    """L1: aero frozen at the reference speed, grip and power constant."""
    car = vehicle.car
    density = vehicle.aero.density
    front, rear, drag = vehicle.aero.forces_N(REF_SPEED_MPS)
    q = 0.5 * density * REF_SPEED_MPS**2
    power = vehicle.engine.peak_power_W + vehicle.ers_power_W
    point = PointMass(
        mass_kg=vehicle.mass_kg,
        mu=vehicle.tyre["mu_ref"],
        cl_a_m2=(front + rear) / q,
        cd_a_m2=drag / q,
        power_W=power * vehicle.drivetrain.efficiency,
        air_density_kgpm3=density,
        rolling_resistance=vehicle.rolling_resistance,
    )
    return PointMassModel(
        point,
        weight_front_frac=vehicle.front_frac,
        cg_height_m=vehicle.cg_height_m,
        wheelbase_m=car.chassis.wheelbase_m,
        aero_front_frac=front / (front + rear),
        brake_force_max_N=vehicle.brake_force_max_N,
        derate=vehicle.derate_factor,
    )


MODELS = {"L1": _point_mass_model, "L2": SingleTrack}
FIDELITIES = ("full", "fast")


def _summary(vehicle: Vehicle, model) -> CarSummary:
    front, rear, drag = model.aero_forces(REF_SPEED_MPS)
    return CarSummary(
        total_mass_kg=vehicle.mass_kg,
        fuel_mass_kg=vehicle.fuel_mass_kg,
        cg_height_m=vehicle.cg_height_m,
        weight_front_frac=vehicle.front_frac,
        peak_power_W=vehicle.engine.peak_power_W + vehicle.ers_power_W,
        peak_torque_Nm=vehicle.engine.peak_torque_Nm,
        downforce_ref_N=front + rear,
        drag_ref_N=drag,
        aero_balance_front_frac=front / (front + rear),
    )


def _sector_times(track: Track, path: Path, times: list[float]) -> list[float]:
    def time_at(s: float) -> float:
        i, share = path.locate(s)
        return times[i] + (times[i + 1] - times[i]) * share

    marks = [time_at(sector.start_s_m) for sector in track.sectors] + [times[-1]]
    return [later - earlier for earlier, later in zip(marks, marks[1:])]


def _record_lap(vehicle: Vehicle, path: Path, lap: Lap) -> Recorder:
    recorder = Recorder(vehicle)
    n = len(path.curvature_1pm)
    temps = lap.temperatures
    for node in range(n + 1):
        i = node % n  # the last node closes the lap
        v = lap.speeds[node]
        recorder.add(
            path.nodes_m[node],
            lap.times[node],
            path.x_m[node],
            path.y_m[node],
            v,
            v * v * path.curvature_1pm[i],
            lap.states[i],
            temps.tyre_front[node],
            temps.tyre_rear[node],
            temps.engine[node],
            temps.brake(node),
            lap.ers_soc[node],
            lap.ers_limited[i],
        )
    return recorder


def _wear(vehicle: Vehicle, unit, lap: Lap) -> tuple[dict[str, float], float]:
    """The chance that each part lasts a race of laps like this one, and how far
    past its limit the worst part got.
    """
    c = vehicle.calibration.value
    durations = [b - a for a, b in zip(lap.times, lap.times[1:])]
    nodes = lap.temperatures.engine
    pistons = [
        mean_piston_speed_mps(
            unit.displacement_m3,
            unit.cylinders,
            state.rpm,
            c("engine.bore_stroke_ratio"),
        )
        for state in lap.states
    ]
    measured = (
        (
            "engine_thermal",
            [(a + b) / 2 for a, b in zip(nodes, nodes[1:])],
            max(nodes),
            c("reliability.engine_temp_threshold_C"),
            c("reliability.engine_temp_limit_C"),
        ),
        (
            "engine_mechanical",
            pistons,
            max(pistons),
            c("reliability.piston_speed_threshold_mps"),
            c("reliability.piston_speed_limit_mps"),
        ),
    )
    parts, peak = {}, -math.inf
    for name, values, highest, threshold, limit in measured:
        parts[name] = math.exp(
            -mean_hazard(
                values,
                durations,
                threshold,
                limit,
                sharpness=c("reliability.hazard_sharpness"),
                failure_at_limit=c("reliability.failure_at_limit"),
            )
        )
        peak = max(peak, excess(highest, threshold, limit))
    return parts, peak


def _tyre_wear(vehicle: Vehicle, lap: Lap) -> tuple[dict[str, float], bool]:
    """The chance that each axle's tyres last, and whether one falls short even
    of the shortest stint.
    """
    c = vehicle.calibration.value
    shortest = stint_m(RACE_DISTANCE_M, vehicle.max_pit_stops)
    parts = {
        name: tyre_reliability(
            life,
            shortest,
            span=c("reliability.tyre_wear_span"),
            sharpness=c("reliability.hazard_sharpness"),
            failure_at_limit=c("reliability.failure_at_limit"),
        )
        for name, life in zip(("tyre_front", "tyre_rear"), lap.tyre_life_m)
    }
    short = any(life is not None and life < shortest for life in lap.tyre_life_m)
    return parts, short


def _lap(vehicle: Vehicle, model, test: LapTest, common: dict) -> LapResult:
    track = test.track
    if not track.closed:
        raise ValueError("a lap needs a closed track")
    c = vehicle.calibration.value
    unit = vehicle.car.power_unit

    if common["fidelity"] == "fast":
        path = coarse_path(track, FAST_SEGMENT_M, FAST_CURVATURE_TOLERANCE_1PM)
    else:
        path = full_path(track)
    lap = run_lap(vehicle, model, path, INTACT)
    parts, peak = _wear(vehicle, unit, lap)
    damage = lap_damage(
        peak,
        damage_span=c("reliability.damage_span"),
        min_power_factor=c("reliability.min_power_factor"),
    )
    converged = lap.converged
    if damage.retirement_risk > 0:
        lap = run_lap(vehicle, model, path, damage)
        converged = converged and lap.converged
    # The tyres of the lap that is shown.
    tyres, tyres_short = _tyre_wear(vehicle, lap)
    parts = {**parts, **tyres}
    reliability = 0.0 if damage.retired else math.prod(parts.values())

    recorder = _record_lap(vehicle, path, lap)
    samples = recorder.series()
    warnings = recorder.warnings()
    if reliability < c("reliability.low_below"):
        warnings.append(Warning(code="reliability_low", at_s_m=None, severity="warn"))
    if damage.retirement_risk > 0:
        warnings.append(Warning(code="vehicle_damage", at_s_m=None, severity="warn"))
    if damage.retired:
        warnings.append(Warning(code="retired", at_s_m=None, severity="critical"))
    if tyres_short:
        warnings.append(Warning(code="tyre_wear", at_s_m=None, severity="warn"))
    if not converged:
        warnings.append(Warning(code="not_converged", at_s_m=None, severity="warn"))

    return LapResult(
        **common,
        warnings=warnings,
        test_type="lap",
        track_slug=track.slug,
        lap_time_s=lap.times[-1],
        sector_times_s=_sector_times(track, path, lap.times),
        v_max_mps=max(samples.v_mps),
        v_min_mps=min(samples.v_mps),
        ay_max_g=max(abs(a) for a in samples.ay_g),
        ax_brake_max_g=max(0.0, -min(samples.ax_g)),
        tire_temp_max_C=max(samples.tire_temp_front_C + samples.tire_temp_rear_C),
        engine_temp_max_C=max(samples.engine_temp_C),
        reliability_index=reliability,
        retirement_risk=damage.retirement_risk,
        reliability_parts=ReliabilityParts(**parts),
        tyre_life_front_m=lap.tyre_life_m[0],
        tyre_life_rear_m=lap.tyre_life_m[1],
        pit_stops=lap.pit_stops,
        samples=samples,
    )


def _straight(vehicle: Vehicle, model, test: StraightTest, common: dict):
    if test.mode not in ("accel", "brake"):
        raise ValueError(f"unknown mode: {test.mode}")
    braking = test.mode == "brake"
    v_start = test.v_start_mps
    if v_start is None:
        v_start = V_300KPH_MPS if braking else 0.0
    v_end = test.v_end_mps
    if v_end is None:
        v_end = 0.0 if braking else V_300KPH_MPS
    if not (v_end < v_start if braking else v_end > v_start):
        raise ValueError("v_end_mps is on the wrong side of v_start_mps")

    run = run_straight(vehicle, model, v_start, v_end, braking)
    return StraightResult(
        **common,
        warnings=run.recorder.warnings(),
        test_type="straight",
        track_slug=None,
        mode=test.mode,
        duration_s=run.duration_s,
        distance_m=run.distance_m,
        v_end_mps=run.v_end_mps,
        samples=run.recorder.series(),
    )


def _corner(vehicle: Vehicle, model, test: CornerTest, common: dict):
    if not test.radius_m > 0:
        raise ValueError("radius_m must be positive")
    run = run_corner(vehicle, model, test.radius_m)
    return CornerResult(
        **common,
        warnings=run.recorder.warnings(),
        test_type="corner",
        track_slug=None,
        radius_m=test.radius_m,
        v_max_mps=run.v_max_mps,
        ay_max_g=run.ay_max_g,
        balance=run.balance,
        understeer_gradient_deg_per_g=run.gradient_deg_per_g,
        samples=run.recorder.series(),
    )


def _wind(vehicle: Vehicle, model, test: WindTest, common: dict):
    speeds = list(test.speeds_mps)
    forces = [model.aero_forces(v) for v in speeds]
    downforce = [front + rear for front, rear, _ in forces]
    drag = [d for _, _, d in forces]
    return WindResult(
        **common,
        warnings=[],
        test_type="wind",
        track_slug=None,
        speed_mps=speeds,
        downforce_N=downforce,
        drag_N=drag,
        balance_front_frac=[f / (f + r) for f, r, _ in forces],
        lift_drag_ratio=[down / d for down, d in zip(downforce, drag)],
    )


_RUNNERS = {LapTest: _lap, StraightTest: _straight, CornerTest: _corner, WindTest: _wind}


def model_version(calibration: Calibration, level: str = "L2") -> str:
    """The model_version that simulate() writes into its results."""
    if level not in MODELS:
        raise ValueError(f"unknown level: {level}")
    return f"sim-{level}-{MODEL_SEMVER}+cal.{calibration.hash8}"


def simulate(
    car: CarSpec,
    calibration: Calibration,
    test,
    level: str = "L2",
    fidelity: str = "full",
):
    """Run one test. The same inputs always give the same SimResult.

    fidelity "fast" only coarsens the track of a lap; the other tests have none.
    """
    version = model_version(calibration, level)
    if fidelity not in FIDELITIES:
        raise ValueError(f"unknown fidelity: {fidelity}")
    runner = _RUNNERS[type(test)]
    vehicle = Vehicle(car, calibration, test.fuel_mode)
    model = MODELS[level](vehicle)
    common = {
        "schema_version": 1,
        "fidelity": fidelity,
        "model_version": version,
        "spec_hash": spec_hash(car),
        "summary": _summary(vehicle, model),
    }
    return runner(vehicle, model, test, common)
