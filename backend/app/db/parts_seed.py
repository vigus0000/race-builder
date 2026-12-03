"""The parts catalog and the budget (docs/contract.md section 9.3).

Costs and the limit are game settings, not calibration values; they were agreed
in docs/decisions/0008-s4-designer.md section 5. Ask before changing them.
"""

import sqlite3

from app.db.repositories import parts_catalog
from app.db.repositories.parts_catalog import PartRow

BUDGET_LIMIT = 1300.0

# (path, minimum, maximum, cost at the maximum). The limits are the validation
# ranges of contract section 3. A cost of 0 marks a setting, not hardware.
_RANGES: tuple[tuple[str, float, float, float], ...] = (
    ("power_unit.displacement_m3", 0.0005, 0.012, 600.0),
    ("power_unit.boost_ratio", 1.0, 4.0, 150.0),
    ("power_unit.max_rpm", 4000.0, 22000.0, 200.0),
    ("power_unit.ers_capacity_J", 0.0, 5e7, 200.0),
    ("power_unit.ers_power_W", 0.0, 1.5e6, 200.0),
    ("aero.front_wing.angle_deg", 0.0, 45.0, 0.0),
    ("aero.front_wing.area_m2", 0.05, 1.5, 60.0),
    ("aero.rear_wing.angle_deg", 0.0, 45.0, 0.0),
    ("aero.rear_wing.area_m2", 0.05, 1.5, 60.0),
    ("aero.diffuser_angle_deg", 0.0, 30.0, 60.0),
    ("aero.ride_height_front_m", 0.01, 0.15, 0.0),
    ("aero.ride_height_rear_m", 0.01, 0.20, 0.0),
    ("aero.frontal_area_m2", 0.6, 2.5, 0.0),
    ("chassis.wheelbase_m", 2.0, 4.5, 0.0),
    ("chassis.track_front_m", 1.2, 2.4, 0.0),
    ("chassis.track_rear_m", 1.2, 2.4, 0.0),
    ("chassis.spring_rate_front_Npm", 2e4, 8e5, 0.0),
    ("chassis.spring_rate_rear_Npm", 2e4, 8e5, 0.0),
    ("chassis.damper_rate_front_Nspm", 1e3, 5e4, 0.0),
    ("chassis.damper_rate_rear_Nspm", 1e3, 5e4, 0.0),
    ("chassis.arb_front_Nm_per_rad", 0.0, 2e5, 0.0),
    ("chassis.arb_rear_Nm_per_rad", 0.0, 2e5, 0.0),
    ("tires.width_m", 0.20, 0.55, 80.0),
    ("tires.rolling_radius_m", 0.25, 0.45, 0.0),
    ("brakes.disc_diameter_m", 0.20, 0.45, 60.0),
    ("brakes.bias_front", 0.3, 0.8, 0.0),
    ("cooling.radiator_area_m2", 0.05, 1.5, 80.0),
    ("cooling.inlet_area_m2", 0.005, 0.15, 20.0),
    ("weight.ballast_mass_kg", 0.0, 200.0, 0.0),
    ("weight.ballast_x_frac", 0.0, 1.0, 0.0),
    ("weight.ballast_height_m", 0.05, 1.0, 0.0),
    ("livery.number", 0.0, 99.0, 0.0),
)

_WING_ELEMENTS = {1: 10.0, 2: 20.0, 3: 30.0, 4: 40.0, 5: 50.0}

_OPTIONS: dict[str, dict] = {
    "power_unit.cylinders": {6: 100.0, 7: 120.0, 8: 140.0, 9: 160.0, 10: 180.0},
    "power_unit.aspiration": {"na": 0.0, "turbo": 80.0},
    "aero.front_wing.elements": _WING_ELEMENTS,
    "aero.rear_wing.elements": _WING_ELEMENTS,
    "chassis.monocoque_material": {
        "aluminium": 40.0,
        "carbon_composite": 120.0,
        "titanium": 160.0,
    },
    "chassis.suspension_type": {"pushrod": 20.0, "pullrod": 30.0},
    "tires.compound": {"hard": 20.0, "medium": 40.0, "soft": 70.0},
    "brakes.material": {"steel": 20.0, "carbon_carbon": 80.0},
    "livery.pattern": {"solid": 0.0, "stripe": 0.0, "checker": 0.0, "gradient": 0.0},
}

# Fields typed in freely, at a fixed cost.
_FREE: dict[str, float] = {
    "livery.primary_color": 0.0,
    "livery.secondary_color": 0.0,
}

PARTS: tuple[PartRow, ...] = (
    *(PartRow(path, low, high, cost) for path, low, high, cost in _RANGES),
    *(
        PartRow(f"{path}={value}", None, None, cost)
        for path, options in _OPTIONS.items()
        for value, cost in options.items()
    ),
    *(PartRow(path, None, None, cost) for path, cost in _FREE.items()),
)


def seed_parts(conn: sqlite3.Connection) -> None:
    """Rewrite the whole catalog. Safe to run repeatedly."""
    parts_catalog.replace_all(conn, PARTS)
