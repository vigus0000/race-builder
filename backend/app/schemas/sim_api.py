"""Bodies of the simulation endpoints (docs/contract.md sections 5.1, 6 and 9)."""

from typing import Annotated, Any, Literal

from pydantic import Field, ValidationInfo, field_validator

from app.schemas.base import ContractModel
from app.schemas.car import CarSpec
from app.schemas.result import SimResult
from app.schemas.track import SLUG_PATTERN

SQLITE_MAX_INT = 2**63 - 1
# Appendix A.5. Repeated here because the physics core imports the schemas.
_V_300KPH_MPS = 83.333

TestType = Literal["wind", "straight", "corner", "lap"]
Fidelity = Literal["full", "fast"]
FuelMode = Literal["race", "final_lap"]
Speed = Annotated[float, Field(ge=0.0, le=150.0)]
SweepSpeed = Annotated[float, Field(ge=5.0, le=150.0)]
TrackSlug = Annotated[str, Field(pattern=SLUG_PATTERN)]


class WindParams(ContractModel):
    speeds_mps: list[SweepSpeed] = Field(
        default=[float(v) for v in range(20, 101, 10)], min_length=1, max_length=60
    )

    @field_validator("speeds_mps")
    @classmethod
    def _increasing(cls, speeds: list[float]) -> list[float]:
        if any(later <= earlier for earlier, later in zip(speeds, speeds[1:])):
            raise ValueError("speeds_mps must strictly increase")
        return speeds


class StraightParams(ContractModel):
    mode: Literal["accel", "brake"] = "accel"
    # Omitted speeds depend on the mode and are filled in here.
    v_start_mps: Speed | None = Field(default=None, validate_default=True)
    v_end_mps: Speed | None = Field(default=None, validate_default=True)

    @field_validator("v_start_mps")
    @classmethod
    def _default_start(cls, value: float | None, info: ValidationInfo):
        if value is None:
            return _V_300KPH_MPS if info.data.get("mode") == "brake" else 0.0
        return value

    @field_validator("v_end_mps")
    @classmethod
    def _check_end(cls, value: float | None, info: ValidationInfo):
        mode, start = info.data.get("mode"), info.data.get("v_start_mps")
        if value is None:
            value = 0.0 if mode == "brake" else _V_300KPH_MPS
        if mode is None or start is None:  # already reported
            return value
        if mode == "accel" and not value > start:
            raise ValueError("accel needs v_end_mps above v_start_mps")
        if mode == "brake" and not value < start:
            raise ValueError("brake needs v_end_mps below v_start_mps")
        return value


class CornerParams(ContractModel):
    radius_m: float = Field(default=100.0, ge=10.0, le=1000.0)


TestParams = WindParams | StraightParams | CornerParams
_PARAMS: dict[str, type[ContractModel]] = {
    "wind": WindParams,
    "straight": StraightParams,
    "corner": CornerParams,
}


class CarVersionRef(ContractModel):
    car_version_id: int = Field(ge=1, le=SQLITE_MAX_INT)


def _car_or_reference(value: Any) -> CarSpec | CarVersionRef:
    """Validate against one of the two shapes, so error paths name the field."""
    if isinstance(value, CarVersionRef) or (
        isinstance(value, dict) and "car_version_id" in value
    ):
        return CarVersionRef.model_validate(value)
    return CarSpec.model_validate(value)


class SimRequest(ContractModel):
    car: CarSpec | CarVersionRef
    test_type: TestType
    fidelity: Fidelity
    # Declared after test_type: both are checked against it.
    track_slug: TrackSlug | None = Field(default=None, validate_default=True)
    fuel_mode: FuelMode = "race"
    params: TestParams | None = None

    @field_validator("car", mode="wrap")
    @classmethod
    def _car(cls, value: Any, _):
        return _car_or_reference(value)

    @field_validator("track_slug")
    @classmethod
    def _track_for_laps_only(cls, slug: str | None, info: ValidationInfo):
        test_type = info.data.get("test_type")
        if test_type == "lap" and slug is None:
            raise ValueError("a lap needs a track_slug")
        if test_type not in (None, "lap") and slug is not None:
            raise ValueError("only a lap takes a track_slug")
        return slug

    @field_validator("params", mode="wrap")
    @classmethod
    def _params_of_the_test(cls, value: Any, _, info: ValidationInfo):
        test_type = info.data.get("test_type")
        if value is None or test_type is None:
            return None
        if test_type == "lap":
            raise ValueError("a lap has no params")
        return _PARAMS[test_type].model_validate(value)

    def full_params(self) -> TestParams | None:
        """The params with every default; None for a lap, which has none."""
        if self.params is not None or self.test_type == "lap":
            return self.params
        return _PARAMS[self.test_type]()


class SimResponse(ContractModel):
    run_id: int
    cached: bool
    elapsed_ms: float
    result: SimResult


class TrackSummary(ContractModel):
    slug: str
    name: str
    source: str
    downforce_class: Literal["low", "mid", "high"]
    closed: bool
    length_m: float


class RunRecord(ContractModel):
    run_id: int
    result: SimResult


class EstimateRequest(ContractModel):
    car: CarSpec
    # null: the example car.
    base: CarSpec | CarVersionRef | None = None
    track_slug: TrackSlug

    @field_validator("base", mode="wrap")
    @classmethod
    def _base(cls, value: Any, _):
        return None if value is None else _car_or_reference(value)


class Metrics(ContractModel):
    """Values of one car, or the difference of two, so none has a range."""

    lap_time_s: float
    v_max_mps: float
    ay_max_g: float
    brake_dist_300_0_m: float
    tire_temp_max_C: float
    engine_temp_max_C: float
    reliability_index: float
    downforce_ref_N: float
    drag_ref_N: float
    total_mass_kg: float
    peak_power_W: float


MetricName = Literal[
    "lap_time_s",
    "v_max_mps",
    "ay_max_g",
    "brake_dist_300_0_m",
    "tire_temp_max_C",
    "engine_temp_max_C",
    "reliability_index",
    "downforce_ref_N",
    "drag_ref_N",
    "total_mass_kg",
    "peak_power_W",
]


class EstimateResult(ContractModel):
    fidelity: Literal["fast"]
    model_version: str
    current: Metrics
    base: Metrics
    delta: Metrics
    uncertainty_pct: float
    main_cost: MetricName | None
