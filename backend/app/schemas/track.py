"""Track (docs/contract.md section 4)."""

import math
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from app.schemas.base import ContractModel, SchemaVersion

MIN_SAMPLES = 20
CLOSURE_TOLERANCE_RAD = 0.05
SLUG_PATTERN = r"^[a-z0-9-]{1,40}$"

_ARRAYS = ("x_m", "y_m", "curvature_1pm", "grade", "bank_rad", "friction_scale")


class Sector(ContractModel):
    name: str
    start_s_m: float


class Track(ContractModel):
    schema_version: SchemaVersion
    slug: str = Field(pattern=SLUG_PATTERN)
    name: str = Field(min_length=1, max_length=60)
    source: str
    downforce_class: Literal["low", "mid", "high"]
    closed: bool
    ds_m: float = Field(ge=0.5, le=5.0)
    x_m: list[float]
    y_m: list[float]
    curvature_1pm: list[Annotated[float, Field(ge=-0.2, le=0.2)]]
    grade: list[Annotated[float, Field(ge=-0.3, le=0.3)]]
    bank_rad: list[Annotated[float, Field(ge=-0.5, le=0.5)]]
    friction_scale: list[Annotated[float, Field(ge=0.5, le=1.5)]]
    sectors: list[Sector] = Field(min_length=2, max_length=5)

    @property
    def length_m(self) -> float:
        return len(self.x_m) * self.ds_m

    @field_validator("source")
    @classmethod
    def _source_not_blank(cls, source: str) -> str:
        if not source.strip():
            raise ValueError("source must not be empty")
        return source

    @model_validator(mode="after")
    def _check_geometry(self) -> Self:
        count = len(self.x_m)
        if any(len(getattr(self, name)) != count for name in _ARRAYS):
            raise ValueError("sample arrays must have the same length")
        if count < MIN_SAMPLES:
            raise ValueError(f"a track needs at least {MIN_SAMPLES} samples")

        starts = [sector.start_s_m for sector in self.sectors]
        if starts[0] != 0:
            raise ValueError("the first sector must start at 0")
        if any(later <= earlier for earlier, later in zip(starts, starts[1:])):
            raise ValueError("sector starts must strictly increase")
        if starts[-1] >= self.length_m:
            raise ValueError("the last sector must start before the end of the track")

        if self.closed:
            turn = math.fsum(self.curvature_1pm) * self.ds_m
            if abs(abs(turn) - 2 * math.pi) > CLOSURE_TOLERANCE_RAD:
                raise ValueError("a closed track must turn through one full circle")
            gap = math.hypot(self.x_m[-1] - self.x_m[0], self.y_m[-1] - self.y_m[0])
            if gap > self.ds_m:
                raise ValueError("a closed track must end within ds_m of its start")
        return self
