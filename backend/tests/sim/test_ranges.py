"""The example car lands inside the ranges listed in docs/physics.md."""

import re

import pytest

from contract_helpers import REPO_ROOT
from sim_helpers import car, corner_speed, lap, run, top_speed

ROW = re.compile(
    r"^\|\s*`(\w+)`\s*\|\s*([\d.]+)\s*\|\s*([\d.]+)\s*\|[^|]*\|([^|]*)\|\s*$", re.MULTILINE
)


def documented_range(name: str) -> tuple[float, float]:
    text = (REPO_ROOT / "docs" / "physics.md").read_text(encoding="utf-8")
    section = text.split("## 範圍檢驗", 1)[1].split("\n## ", 1)[0]
    for key, low, high, source in ROW.findall(section):
        if key == name:
            assert "http" in source, f"{name} needs a source"
            return float(low), float(high)
    raise AssertionError(f"{name} is not listed in docs/physics.md")


def max_lateral_g():
    from app.sim import CornerTest

    return run(car(), CornerTest(radius_m=150.0, fuel_mode="final_lap")).ay_max_g


MEASUREMENTS = {
    "total_mass_kg": lambda: lap(car()).summary.total_mass_kg,
    "peak_power_W": lambda: lap(car()).summary.peak_power_W,
    "ay_max_g": max_lateral_g,
    "top_speed_mps": lambda: top_speed(car()),
    "race_fuel_mass_kg": lambda: lap(car(), fuel_mode="race").summary.fuel_mass_kg,
}


@pytest.mark.parametrize("name", MEASUREMENTS)
def test_example_car_is_in_range(name):
    low, high = documented_range(name)

    value = MEASUREMENTS[name]()

    assert low <= value <= high, f"{name} = {value}"
