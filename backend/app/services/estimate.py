"""The effect of a design against a base car (docs/contract.md section 6)."""

import sqlite3
from pathlib import Path

from app.db.repositories import tracks
from app.schemas.car import CarSpec
from app.schemas.result import CornerResult, LapResult, StraightResult
from app.schemas.sim_api import (
    CornerParams,
    EstimateResult,
    MetricName,
    Metrics,
    StraightParams,
)
from app.services import simulation
from app.sim import (
    FAST_DAMAGED_LAP_UNCERTAINTY_PCT,
    FAST_LAP_UNCERTAINTY_PCT,
    Calibration,
    model_version,
)

EXAMPLE_CAR = (
    Path(__file__).resolve().parents[3] / "shared" / "fixtures" / "cars" / "example.json"
)

# main_cost (docs/contract.md section 6): game rules, not calibration.
# (metric, sign of a worse delta, limit of the value alone, weight), in the order
# that settles a tie.
_COST_RULES: tuple[tuple[MetricName, int, float, float], ...] = (
    ("v_max_mps", -1, 1.0, 1.0),
    ("ay_max_g", -1, 0.05, 1.0),
    ("brake_dist_300_0_m", 1, 2.0, 1.0),
    ("engine_temp_max_C", 1, 3.0, 0.5),
    ("reliability_index", -1, 0.02, 1.5),
)
_WEIGHTED_LIMIT = 2.0


def main_cost(delta: Metrics) -> MetricName | None:
    """The value a design loses most of, or None when it loses too little."""
    scores: dict[MetricName, float] = {}
    past_limit: list[MetricName] = []
    for name, sign, limit, weight in _COST_RULES:
        worse = sign * getattr(delta, name)
        if worse <= 0:
            continue
        scores[name] = weight * worse / limit
        if worse > limit:
            past_limit.append(name)
    if past_limit:
        return max(past_limit, key=scores.__getitem__)
    if sum(scores.values()) >= _WEIGHTED_LIMIT:
        return max(scores, key=scores.__getitem__)
    return None


def example_car() -> CarSpec:
    return CarSpec.model_validate_json(EXAMPLE_CAR.read_text(encoding="utf-8"))


def metrics_from_results(
    lap: LapResult, straight_brake: StraightResult, corner: CornerResult
) -> Metrics:
    """Used for estimates and for full runs alike, so the two can be compared."""
    return Metrics(
        lap_time_s=lap.lap_time_s,
        v_max_mps=lap.v_max_mps,
        # The lap's own peak can be a flat out corner, which shows speed, not grip.
        ay_max_g=corner.ay_max_g,
        brake_dist_300_0_m=straight_brake.distance_m,
        tire_temp_max_C=lap.tire_temp_max_C,
        engine_temp_max_C=lap.engine_temp_max_C,
        reliability_index=lap.reliability_index,
        downforce_ref_N=lap.summary.downforce_ref_N,
        drag_ref_N=lap.summary.drag_ref_N,
        total_mass_kg=lap.summary.total_mass_kg,
        peak_power_W=lap.summary.peak_power_W,
    )


def _metrics(
    conn: sqlite3.Connection,
    calibration: Calibration,
    car: CarSpec,
    track: tracks.TrackRow,
) -> tuple[Metrics, bool]:
    """The metrics of a car, and whether it was damaged on the lap."""
    lap = simulation.run(conn, calibration, car, "lap", "fast", track=track)
    brake = simulation.run(
        conn, calibration, car, "straight", "fast", params=StraightParams(mode="brake")
    )
    corner = simulation.run(
        conn, calibration, car, "corner", "fast", params=CornerParams()
    )
    metrics = metrics_from_results(lap.result, brake.result, corner.result)
    return metrics, lap.result.retirement_risk > 0


def _difference(current: Metrics, base: Metrics) -> Metrics:
    return Metrics(
        **{
            name: getattr(current, name) - getattr(base, name)
            for name in Metrics.model_fields
        }
    )


def estimate(
    conn: sqlite3.Connection,
    car: CarSpec,
    base: CarSpec | None,
    track: tracks.TrackRow,
) -> EstimateResult:
    calibration = simulation.load_calibration(conn)
    current, damaged = _metrics(conn, calibration, car, track)
    reference, base_damaged = _metrics(conn, calibration, base or example_car(), track)
    delta = _difference(current, reference)
    uncertainty = FAST_LAP_UNCERTAINTY_PCT
    if damaged or base_damaged:
        uncertainty = FAST_DAMAGED_LAP_UNCERTAINTY_PCT
    return EstimateResult(
        fidelity="fast",
        model_version=model_version(calibration, simulation.LEVEL),
        current=current,
        base=reference,
        delta=delta,
        uncertainty_pct=uncertainty,
        main_cost=main_cost(delta),
    )
