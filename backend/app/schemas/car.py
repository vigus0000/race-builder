"""CarSpec (docs/contract.md section 3).

The ranges are input validation limits, not calibration values. Fields have no
defaults. Cross-field rules C1 to C5 are validators on the later field, so the
error points at that field; keep the field order.
"""

from typing import Annotated, Literal

from pydantic import BeforeValidator, Field, ValidationInfo, field_validator
from pydantic_core import PydanticCustomError

from app.schemas.base import ContractModel, SchemaVersion

# C4 is a decimal limit; this absorbs binary rounding such as 0.171 - 0.071.
_ROUNDING_M = 1e-9
_MAX_RIDE_HEIGHT_DIFFERENCE_M = 0.10


def _rule(reason: str, **context: int) -> PydanticCustomError:
    return PydanticCustomError("contract_rule", reason, context or None)


def _lowercase(value: object) -> object:
    return value.lower() if isinstance(value, str) else value


Color = Annotated[
    str, BeforeValidator(_lowercase), Field(pattern=r"^#[0-9a-f]{6}$")
]
GearRatio = Annotated[float, Field(ge=1.0, le=30.0)]


class PowerUnit(ContractModel):
    cylinders: int = Field(ge=2, le=16)
    displacement_m3: float = Field(ge=0.0005, le=0.012)
    aspiration: Literal["na", "turbo"]
    boost_ratio: float = Field(ge=1.0, le=4.0)
    max_rpm: float = Field(ge=4000.0, le=22000.0)
    gear_ratios: list[GearRatio] = Field(min_length=3, max_length=10)
    ers_capacity_J: float = Field(ge=0.0, le=5e7)
    ers_power_W: float = Field(ge=0.0, le=1.5e6)

    @field_validator("boost_ratio")
    @classmethod
    def _c1(cls, boost: float, info: ValidationInfo) -> float:
        aspiration = info.data.get("aspiration")
        if aspiration == "na" and boost != 1.0:
            raise _rule("aspiration 為 na 時必須等於 1.0")
        if aspiration == "turbo" and not boost > 1.0:
            raise _rule("aspiration 為 turbo 時必須大於 1.0")
        return boost

    @field_validator("gear_ratios")
    @classmethod
    def _c2(cls, ratios: list[float]) -> list[float]:
        for index in range(1, len(ratios)):
            if not ratios[index] < ratios[index - 1]:
                raise _rule("傳動比必須由低檔到高檔嚴格遞減", index=index)
        return ratios

    @field_validator("ers_power_W")
    @classmethod
    def _c3(cls, power: float, info: ValidationInfo) -> float:
        capacity = info.data.get("ers_capacity_J")
        if capacity == 0 and power != 0:
            raise _rule("ers_capacity_J 為 0 時必須等於 0")
        if capacity is not None and capacity > 0 and not power > 0:
            raise _rule("ers_capacity_J 大於 0 時必須大於 0")
        return power


class Wing(ContractModel):
    elements: int = Field(ge=1, le=5)
    angle_deg: float = Field(ge=0.0, le=45.0)
    area_m2: float = Field(ge=0.05, le=1.5)


class Aero(ContractModel):
    front_wing: Wing
    rear_wing: Wing
    diffuser_angle_deg: float = Field(ge=0.0, le=30.0)
    ride_height_front_m: float = Field(ge=0.01, le=0.15)
    ride_height_rear_m: float = Field(ge=0.01, le=0.20)
    frontal_area_m2: float = Field(ge=0.6, le=2.5)

    @field_validator("ride_height_rear_m")
    @classmethod
    def _c4(cls, rear: float, info: ValidationInfo) -> float:
        front = info.data.get("ride_height_front_m")
        if front is not None:
            if abs(rear - front) > _MAX_RIDE_HEIGHT_DIFFERENCE_M + _ROUNDING_M:
                raise _rule("前後離地高度差不得超過 0.10 m")
        return rear


class Chassis(ContractModel):
    wheelbase_m: float = Field(ge=2.0, le=4.5)
    track_front_m: float = Field(ge=1.2, le=2.4)
    track_rear_m: float = Field(ge=1.2, le=2.4)
    monocoque_material: Literal["aluminium", "carbon_composite", "titanium"]
    suspension_type: Literal["pushrod", "pullrod"]
    spring_rate_front_Npm: float = Field(ge=2e4, le=8e5)
    spring_rate_rear_Npm: float = Field(ge=2e4, le=8e5)
    damper_rate_front_Nspm: float = Field(ge=1e3, le=5e4)
    damper_rate_rear_Nspm: float = Field(ge=1e3, le=5e4)
    arb_front_Nm_per_rad: float = Field(ge=0.0, le=2e5)
    arb_rear_Nm_per_rad: float = Field(ge=0.0, le=2e5)

    @field_validator("track_front_m", "track_rear_m")
    @classmethod
    def _c5(cls, track: float, info: ValidationInfo) -> float:
        wheelbase = info.data.get("wheelbase_m")
        if wheelbase is not None and not track < wheelbase:
            raise _rule("輪距必須小於軸距")
        return track


class Tires(ContractModel):
    compound: Literal["soft", "medium", "hard"]
    front_width_m: float = Field(ge=0.20, le=0.50)
    rear_width_m: float = Field(ge=0.20, le=0.55)
    rolling_radius_m: float = Field(ge=0.25, le=0.45)


class Brakes(ContractModel):
    disc_diameter_m: float = Field(ge=0.20, le=0.45)
    material: Literal["steel", "carbon_carbon"]
    bias_front: float = Field(ge=0.3, le=0.8)


class Cooling(ContractModel):
    radiator_area_m2: float = Field(ge=0.05, le=1.5)
    inlet_area_m2: float = Field(ge=0.005, le=0.15)


class Weight(ContractModel):
    fuel_mass_kg: float = Field(ge=0.0, le=250.0)
    ballast_mass_kg: float = Field(ge=0.0, le=200.0)
    ballast_x_frac: float = Field(ge=0.0, le=1.0)
    ballast_height_m: float = Field(ge=0.05, le=1.0)


class Livery(ContractModel):
    primary_color: Color
    secondary_color: Color
    pattern: Literal["solid", "stripe", "checker", "gradient"]
    number: int = Field(ge=0, le=99)


class CarSpec(ContractModel):
    schema_version: SchemaVersion
    power_unit: PowerUnit
    aero: Aero
    chassis: Chassis
    tires: Tires
    brakes: Brakes
    cooling: Cooling
    weight: Weight
    livery: Livery
    # C6: reserved; must stay empty in schema_version 1.
    unlocks: list[str] = Field(max_length=0)
