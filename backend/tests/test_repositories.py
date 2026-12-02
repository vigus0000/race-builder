"""One repository module per table; the connection is always a parameter."""

import json
import sqlite3

import pytest

from contract_helpers import example_car, memory_db, validate_car, with_values


def spec(**changes):
    return validate_car(with_values(example_car(), changes))


def test_create_and_get_player():
    from app.db.repositories import players

    with memory_db() as conn:
        created = players.create(conn, "alice")

        found = players.get(conn, created.id)

        assert (found.id, found.name) == (created.id, "alice")
        assert players.get(conn, created.id + 1) is None


def test_player_names_are_unique():
    from app.db.repositories import players

    with memory_db() as conn:
        players.create(conn, "alice")

        with pytest.raises(sqlite3.IntegrityError):
            players.create(conn, "alice")


def test_cars_belong_to_a_player():
    from app.db.repositories import cars, players

    with memory_db() as conn:
        alice = players.create(conn, "alice")
        bob = players.create(conn, "bob")
        first = cars.create(conn, alice.id, "first")
        cars.create(conn, bob.id, "other")
        second = cars.create(conn, alice.id, "second")

        found = cars.get(conn, first.id)
        owned = cars.list_by_player(conn, alice.id)

        assert (found.player_id, found.name) == (alice.id, "first")
        assert [car.id for car in owned] == [first.id, second.id]
        assert cars.get(conn, 999) is None


def test_car_needs_an_existing_player():
    from app.db.repositories import cars

    with memory_db() as conn:
        with pytest.raises(sqlite3.IntegrityError):
            cars.create(conn, 999, "orphan")


def test_versions_are_numbered_per_car():
    from app.db.repositories import car_versions, cars, players

    with memory_db() as conn:
        player = players.create(conn, "alice")
        a = cars.create(conn, player.id, "a")
        b = cars.create(conn, player.id, "b")

        numbers = [
            car_versions.create(conn, car.id, spec()).version for car in (a, a, b, a)
        ]

        assert numbers == [1, 2, 1, 3]
        assert [v.version for v in car_versions.list_by_car(conn, a.id)] == [1, 2, 3]


def test_stored_version_round_trips_with_the_same_hash():
    from app.db.repositories import car_versions, cars, players
    from app.schemas.hashing import spec_hash

    original = spec(**{"weight.ballast_mass_kg": -0.0, "power_unit.max_rpm": 15000})
    with memory_db() as conn:
        player = players.create(conn, "alice")
        car = cars.create(conn, player.id, "a")
        created = car_versions.create(conn, car.id, original)

        loaded = car_versions.get(conn, created.id)

        assert loaded.car_id == car.id
        assert loaded.schema_version == 1
        assert loaded.spec_hash == spec_hash(original)
        assert spec_hash(loaded.spec) == loaded.spec_hash
        assert loaded.spec == original
        assert car_versions.get(conn, created.id + 1) is None


def test_spec_is_stored_as_canonical_json():
    from app.db.repositories import car_versions, cars, players

    with memory_db() as conn:
        player = players.create(conn, "alice")
        car = cars.create(conn, player.id, "a")
        car_versions.create(conn, car.id, spec())

        stored = conn.execute("SELECT spec_json FROM car_versions").fetchone()[0]

    assert stored == json.dumps(
        example_car(), sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )


def test_old_version_is_migrated_on_load_and_left_unchanged_on_disk():
    from app.db.repositories import car_versions, cars, players

    old = json.dumps(with_values(example_car(), {"schema_version": 0}))
    with memory_db() as conn:
        player = players.create(conn, "alice")
        car = cars.create(conn, player.id, "a")
        conn.execute(
            "INSERT INTO car_versions"
            " (car_id, version, schema_version, spec_json, spec_hash)"
            " VALUES (?, 1, 0, ?, 'old-hash')",
            (car.id, old),
        )

        loaded = car_versions.list_by_car(conn, car.id)[0]
        stored = conn.execute("SELECT spec_json FROM car_versions").fetchone()[0]

    assert loaded.spec.schema_version == 1
    assert loaded.schema_version == 0
    assert stored == old


def test_version_needs_an_existing_car():
    from app.db.repositories import car_versions

    with memory_db() as conn:
        with pytest.raises(sqlite3.IntegrityError):
            car_versions.create(conn, 999, spec())


def test_calibration_entries():
    from app.db.repositories import calibration

    with memory_db() as conn:
        calibration.create(conn, "b.key", 2.0, "kg", "test source")
        calibration.create(conn, "a.key", 1.0, "m", "test source")

        rows = calibration.list_all(conn)

        assert [(r.key, r.value, r.unit, r.source) for r in rows] == [
            ("a.key", 1.0, "m", "test source"),
            ("b.key", 2.0, "kg", "test source"),
        ]


@pytest.mark.parametrize("key, source", [("a.key", "  "), ("taken", "test source")])
def test_calibration_rejects_blank_source_and_duplicate_key(key, source):
    from app.db.repositories import calibration

    with memory_db() as conn:
        calibration.create(conn, "taken", 1.0, "m", "test source")

        with pytest.raises(sqlite3.IntegrityError):
            calibration.create(conn, key, 1.0, "m", source)


def test_parts_catalog_entries():
    from app.db.repositories import parts_catalog

    with memory_db() as conn:
        parts_catalog.create(conn, "tires.compound=soft", cost=5.0)
        parts_catalog.create(
            conn, "aero.front_wing.angle_deg", cost=10.0, min_value=0.0, max_value=45.0
        )

        rows = parts_catalog.list_all(conn)

        assert [(r.key, r.min_value, r.max_value, r.cost) for r in rows] == [
            ("aero.front_wing.angle_deg", 0.0, 45.0, 10.0),
            ("tires.compound=soft", None, None, 5.0),
        ]


@pytest.mark.parametrize(
    "key, values",
    [
        ("taken", {"cost": 1.0}),
        ("a", {"cost": -1.0}),
        ("a", {"cost": 1.0, "min_value": 2.0, "max_value": 1.0}),
        ("a", {"cost": 1.0, "min_value": 1.0}),
        ("a", {"cost": 1.0, "max_value": 1.0}),
    ],
    ids=["duplicate-key", "negative-cost", "min-above-max", "only-min", "only-max"],
)
def test_parts_catalog_rejects_inconsistent_rows(key, values):
    from app.db.repositories import parts_catalog

    with memory_db() as conn:
        parts_catalog.create(conn, "taken", cost=1.0)

        with pytest.raises(sqlite3.IntegrityError):
            parts_catalog.create(conn, key, **values)
