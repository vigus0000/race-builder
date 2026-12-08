"""SimResult (docs/contract.md sections 5.2 to 5.4 and appendix A)."""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from app.schemas.base import ContractModel, SchemaVersion
from app.schemas.track import SLUG_PATTERN

SECTOR_SUM_TOLERANCE_S = 1e-9

Fraction = Annotated[float, Field(ge=0.0, le=1.0)]
NonNegative = Annotated[float, Field(ge=0.0)]
Positive = Annotated[float, Field(gt=0.0)]


def _strictly_increasing(values: list[float]) -> bool:
    return all(later > earlier for earlier, later in zip(values, values[1:]))


class CarSummary(ContractModel):
    total_mass_kg: float
    # Start fuel, computed by the simulator and included in total_mass_kg.
    fuel_mass_kg: NonNegative
    cg_height_m: float
    weight_front_frac: Fraction
    peak_power_W: float
    peak_torque_Nm: float
    downforce_ref_N: float
    drag_ref_N: float
    aero_balance_front_frac: float


class Warning(ContractModel):
    code: Literal[
        "engine_overtemp",
        "tire_overtemp",
        "tire_cold",
        "brake_fade",
        "power_derate",
        "ers_depleted",
        "traction_limited",
        "reliability_low",
        "vehicle_damage",
        "retired",
        "tyre_wear",
        "not_converged",
    ]
    at_s_m: float | None
    severity: Literal["info", "warn", "critical"]


class TimeSeries(ContractModel):
    s_m: list[float] = Field(min_length=2)
    t_s: list[float] = Field(min_length=2)
    x_m: list[float] = Field(min_length=2)
    y_m: list[float] = Field(min_length=2)
    v_mps: list[NonNegative] = Field(min_length=2)
    gear: list[Annotated[int, Field(ge=0)]] = Field(min_length=2)
    rpm: list[float] = Field(min_length=2)
    throttle: list[Fraction] = Field(min_length=2)
    brake: list[Fraction] = Field(min_length=2)
    ax_g: list[float] = Field(min_length=2)
    ay_g: list[float] = Field(min_length=2)
    fz_front_N: list[float] = Field(min_length=2)
    fz_rear_N: list[float] = Field(min_length=2)
    tire_temp_front_C: list[float] = Field(min_length=2)
    tire_temp_rear_C: list[float] = Field(min_length=2)
    engine_temp_C: list[float] = Field(min_length=2)
    brake_temp_C: list[float] = Field(min_length=2)
    ers_soc: list[Fraction] = Field(min_length=2)
    # 0 coast, 1 accelerate, 2 brake, 3 limit.
    drive_state: list[Annotated[int, Field(ge=0, le=3)]] = Field(min_length=2)

    @model_validator(mode="after")
    def _check_invariants(self) -> Self:
        if len({len(getattr(self, name)) for name in type(self).model_fields}) != 1:
            raise ValueError("sample arrays must have the same length")
        if not _strictly_increasing(self.s_m):
            raise ValueError("s_m must strictly increase")
        if self.t_s[0] != 0 or not _strictly_increasing(self.t_s):
            raise ValueError("t_s must start at 0 and strictly increase")
        if any(t * b != 0 for t, b in zip(self.throttle, self.brake)):
            raise ValueError("throttle and brake must never be used together")
        return self


class _ResultBase(ContractModel):
    schema_version: SchemaVersion
    fidelity: Literal["full", "fast"]
    model_version: str = Field(
        pattern=r"^sim-L[0-9]+-[0-9]+\.[0-9]+\.[0-9]+\+cal\.[0-9a-f]{8}$"
    )
    spec_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    summary: CarSummary
    warnings: list[Warning]


class ReliabilityParts(ContractModel):
    """The chance that each part lasts the race (docs/decisions/0010)."""

    engine_thermal: Fraction
    engine_mechanical: Fraction
    tyre_front: Fraction
    tyre_rear: Fraction


class LapResult(_ResultBase):
    test_type: Literal["lap"]
    track_slug: str = Field(pattern=SLUG_PATTERN)
    lap_time_s: float
    sector_times_s: list[float] = Field(min_length=2, max_length=5)
    v_max_mps: float
    v_min_mps: float
    ay_max_g: float
    ax_brake_max_g: NonNegative
    tire_temp_max_C: float
    engine_temp_max_C: float
    reliability_index: Fraction
    # How badly the car is damaged on this lap; 1 is out of the race.
    retirement_risk: Fraction
    reliability_parts: ReliabilityParts
    # How far a set of tyres goes when driven like this; None if not computed.
    tyre_life_front_m: Positive | None
    tyre_life_rear_m: Positive | None
    pit_stops: int = Field(ge=1, le=3)
    samples: TimeSeries

    @model_validator(mode="after")
    def _check_times(self) -> Self:
        if self.lap_time_s != self.samples.t_s[-1]:
            raise ValueError("lap_time_s must equal the last sample time")
        if abs(sum(self.sector_times_s) - self.lap_time_s) > SECTOR_SUM_TOLERANCE_S:
            raise ValueError("sector times must add up to lap_time_s")
        return self


class StraightResult(_ResultBase):
    test_type: Literal["straight"]
    track_slug: None
    mode: Literal["accel", "brake"]
    duration_s: float
    distance_m: float
    v_end_mps: float
    samples: TimeSeries

    @model_validator(mode="after")
    def _check_duration(self) -> Self:
        if self.duration_s != self.samples.t_s[-1]:
            raise ValueError("duration_s must equal the last sample time")
        return self


class CornerResult(_ResultBase):
    test_type: Literal["corner"]
    track_slug: None
    radius_m: float
    v_max_mps: float
    ay_max_g: float
    balance: Literal["understeer", "neutral", "oversteer"]
    understeer_gradient_deg_per_g: float
    samples: TimeSeries


class WindResult(_ResultBase):
    test_type: Literal["wind"]
    track_slug: None
    speed_mps: list[float] = Field(min_length=1)
    downforce_N: list[float] = Field(min_length=1)
    drag_N: list[float] = Field(min_length=1)
    balance_front_frac: list[float] = Field(min_length=1)
    lift_drag_ratio: list[float] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_sweep(self) -> Self:
        arrays = (
            self.speed_mps,
            self.downforce_N,
            self.drag_N,
            self.balance_front_frac,
            self.lift_drag_ratio,
        )
        if len({len(values) for values in arrays}) != 1:
            raise ValueError("wind arrays must have the same length")
        if any(warning.at_s_m is not None for warning in self.warnings):
            raise ValueError("wind warnings have no position")
        return self


SimResult = Annotated[
    LapResult | StraightResult | CornerResult | WindResult,
    Field(discriminator="test_type"),
]
