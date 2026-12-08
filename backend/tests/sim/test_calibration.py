"""Calibration comes from the database table, and every value has a source."""

import pytest

from contract_helpers import REPO_ROOT, memory_db
from sim_helpers import LEVELS, STRESSED, car, project_calibration, run, stadium

PREFIXES = ("公開資料：", "估計：", "遊戲設定：")


def seeded_rows(times: int = 1):
    from app.db.calibration_seed import seed_calibration
    from app.db.repositories import calibration

    with memory_db() as conn:
        for _ in range(times):
            seed_calibration(conn)
        return [(r.key, r.value, r.unit, r.source) for r in calibration.list_all(conn)]


def test_every_value_has_a_labelled_source():
    rows = seeded_rows()

    assert rows
    for key, _, unit, source in rows:
        assert unit.strip(), key
        assert source.startswith(PREFIXES), key
        detail = source.split("：", 1)[1].strip()
        assert detail, key
        if source.startswith("公開資料："):
            assert "http" in detail, key
        if source.startswith("估計："):
            assert len(detail) >= 10, f"{key}: say how it was estimated"


def test_seeding_twice_changes_nothing():
    assert seeded_rows(2) == seeded_rows(1)


def test_every_key_is_documented():
    keys = [row[0] for row in seeded_rows()]
    text = (REPO_ROOT / "docs" / "physics.md").read_text(encoding="utf-8")

    assert [key for key in keys if f"`{key}`" not in text] == []


def test_source_is_required():
    from app.db.repositories.calibration import CalibrationRow
    from app.sim import Calibration

    with pytest.raises(ValueError):
        Calibration.from_rows([CalibrationRow(1, "a.key", 1.0, "m", "  ")])


def test_an_empty_calibration_cannot_simulate():
    from app.sim import Calibration, MissingCalibration, WindTest, simulate

    with pytest.raises(MissingCalibration):
        simulate(car(), Calibration.from_rows([]), WindTest())


@pytest.mark.parametrize(
    "key",
    [
        "environment.air_density_kgpm3",
        "engine.temp_limit_C",
        "reliability.damage_span",
        "reliability.engine_temp_limit_C",
        "reliability.tyre_wear_span",
        "tire.wear_capacity_medium_J",
        "tire.wear_grip_loss",
    ],
)
def test_there_is_no_fallback_for_a_missing_value(key):
    from app.sim import LapTest, MissingCalibration

    with pytest.raises(MissingCalibration, match=key.replace(".", r"\.")):
        run(car(), LapTest(stadium()), calibration=project_calibration().without(key))


def variants():
    yield car()
    yield car(STRESSED)
    yield car({"power_unit.aspiration": "na", "power_unit.boost_ratio": 1.0})
    yield car({"power_unit.ers_capacity_J": 0.0, "power_unit.ers_power_W": 0.0})
    for material in ("aluminium", "titanium"):
        yield car({"chassis.monocoque_material": material})
    for compound in ("soft", "hard"):
        yield car({"tires.compound": compound})
    yield car({"brakes.material": "steel"})
    yield car({"chassis.suspension_type": "pullrod"})


def test_every_calibration_value_is_used(monkeypatch):
    from app.sim import Calibration, CornerTest, LapTest, StraightTest, WindTest

    calibration = project_calibration()
    original = Calibration.value
    used = set()

    def recording(self, key):
        used.add(key)
        return original(self, key)

    monkeypatch.setattr(Calibration, "value", recording)
    for spec in variants():
        for level in LEVELS:
            for test in (
                LapTest(stadium()),
                StraightTest(mode="brake"),
                CornerTest(),
                WindTest(),
            ):
                run(spec, test, level, calibration=calibration)

    assert sorted({row[0] for row in seeded_rows()} - used) == []
