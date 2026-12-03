"""sim_hash: the cache identity of a car (docs/contract.md section 7.3)."""

import re

from contract_helpers import example_car, with_values
from s3_helpers import repainted


def sim_hash(data: dict) -> str:
    from app.schemas.hashing import sim_hash as function

    return function(data)


def test_sim_hash_is_a_sha256_of_something_else_than_spec_hash():
    from app.schemas.hashing import spec_hash

    car = example_car()

    assert re.fullmatch(r"[0-9a-f]{64}", sim_hash(car))
    assert sim_hash(car) != spec_hash(car)


def test_sim_hash_ignores_the_livery():
    car = example_car()

    assert sim_hash(repainted(car)) == sim_hash(car)


def test_sim_hash_follows_every_physical_change():
    car = example_car()
    changed = with_values(car, {"power_unit.displacement_m3": 0.0016000001})

    assert sim_hash(changed) != sim_hash(car)


def test_sim_hash_ignores_how_the_input_is_written():
    car = example_car()
    reordered = dict(reversed(list(car.items())))
    rewritten = with_values(reordered, {"weight.ballast_mass_kg": -0.0})

    assert car["weight"]["ballast_mass_kg"] == 0.0
    assert sim_hash(rewritten) == sim_hash(car)


def test_sim_hash_accepts_a_validated_car():
    from app.schemas import CarSpec

    car = example_car()

    assert sim_hash(CarSpec.model_validate(car)) == sim_hash(car)
