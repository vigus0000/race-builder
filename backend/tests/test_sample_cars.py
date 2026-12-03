"""The sample cars are valid designs to compare against (docs/decisions/0007, V2)."""

import pytest

from contract_helpers import load_fixture
from s3_helpers import SEEDS, calibration, track_file

SAMPLES = ["sample_low_downforce", "sample_mid_downforce", "sample_high_downforce"]


def race_lap(name: str, slug: str):
    from app.schemas import CarSpec, Track
    from app.sim import LapTest, simulate

    spec = CarSpec.model_validate(load_fixture(f"cars/{name}.json"))
    test = LapTest(Track.model_validate(track_file(slug)))
    return simulate(spec, calibration(), test, fidelity="fast")


@pytest.mark.parametrize("slug", SEEDS)
@pytest.mark.parametrize("name", SAMPLES)
def test_a_sample_car_finishes_a_race_lap_undamaged(name, slug):
    result = race_lap(name, slug)

    assert result.retirement_risk == 0
    codes = {warning.code for warning in result.warnings}
    assert not codes & {"vehicle_damage", "retired", "not_converged"}
