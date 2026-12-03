"""Request and response bodies of the player, car and part endpoints."""

from typing import Annotated

from pydantic import AfterValidator, Field

from app.schemas.base import ContractModel
from app.schemas.car import CarSpec


def _not_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("must not be blank")
    return value


Name = Annotated[str, Field(min_length=1, max_length=40), AfterValidator(_not_blank)]


class PlayerCreate(ContractModel):
    name: Name


class Player(ContractModel):
    id: int
    name: str


class CarCreate(ContractModel):
    name: Name


class Car(ContractModel):
    id: int
    name: str


class CarVersion(ContractModel):
    id: int
    car_id: int
    version: int
    spec_hash: str
    spec: CarSpec


class Part(ContractModel):
    key: str
    min_value: float | None
    max_value: float | None
    cost: float


class DesignSetup(ContractModel):
    budget_limit: float
    default_car: CarSpec
