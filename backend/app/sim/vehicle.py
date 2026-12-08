"""One car assembled from its parts: masses, subsystems and calibration."""

import math

from app.schemas.car import CarSpec
from app.sim.aero import Aero
from app.sim.calibration import Calibration
from app.sim.constants import FUEL_DISTANCES_M
from app.sim.drivetrain import Drivetrain
from app.sim.engine import Engine
from app.sim.model import State
from app.sim.thermal import power_derate_factor


class Vehicle:
    """Everything the models need, read once from the car and the calibration."""

    def __init__(self, car: CarSpec, calibration: Calibration, fuel_mode: str):
        if fuel_mode not in FUEL_DISTANCES_M:
            raise ValueError(f"unknown fuel_mode: {fuel_mode}")
        c = calibration.value
        self.car = car
        self.calibration = calibration
        self.engine = Engine(car, calibration)
        self.drivetrain = Drivetrain(car, calibration, self.engine)
        self.aero = Aero(car, calibration)
        self.fuel_mass_kg = self.engine.fuel_mass_kg(FUEL_DISTANCES_M[fuel_mode])

        masses = self._masses()
        self.mass_kg = sum(mass for mass, _, _ in masses)
        moment_x = sum(mass * x for mass, x, _ in masses)
        moment_z = sum(mass * z for mass, _, z in masses)
        self.front_frac = min(1.0, max(0.0, 1.0 - moment_x / self.mass_kg))
        self.cg_height_m = moment_z / self.mass_kg

        # Share of the lateral load transfer taken by the front axle.
        chassis = car.chassis
        front = (
            chassis.spring_rate_front_Npm * chassis.track_front_m**2 / 2
            + chassis.arb_front_Nm_per_rad
        )
        rear = (
            chassis.spring_rate_rear_Npm * chassis.track_rear_m**2 / 2
            + chassis.arb_rear_Nm_per_rad
        )
        self.roll_share_front = front / (front + rear)

        tyres = car.tires
        width_factor = (tyres.width_m / c("tire.width_ref_m")) ** c(
            "tire.width_exponent"
        )
        self.tyre = {
            "mu_ref": c(f"tire.mu_ref_{tyres.compound}") * width_factor,
            "load_sensitivity": c("tire.load_sensitivity"),
            "fz_ref_N": c("tire.fz_ref_N"),
            "temp_opt_C": c(f"tire.temp_opt_{tyres.compound}_C"),
            "temp_width_C": c("tire.temp_width_C"),
        }
        self.wear_capacity_J = c(f"tire.wear_capacity_{tyres.compound}_J")
        self.wear_hot = (c("tire.wear_hot_margin_K"), c("tire.wear_hot_doubling_K"))
        self.wear_grip_loss = c("tire.wear_grip_loss")
        self.max_pit_stops = round(c("reliability.max_pit_stops"))
        self.mf_lateral = (c("tire.mf_lat_b"), c("tire.mf_lat_c"), c("tire.mf_lat_e"))
        self.rolling_resistance = c("tire.rolling_resistance")

        brakes = car.brakes
        material = "carbon" if brakes.material == "carbon_carbon" else "steel"
        self.brake_force_max_N = (
            c("brake.force_per_diameter_Npm") * brakes.disc_diameter_m
        )
        self.brake_capacity_JpK = self._disc_mass_kg() * c(
            f"brake.{material}_specific_heat_JpkgK"
        )
        self.brake_fade = (
            c(f"brake.{material}_fade_temp_C"),
            c("brake.fade_slope_pK"),
            c("brake.fade_floor"),
        )
        self._brake_conductance = (
            c("brake.conductance_base_WpK"),
            c("brake.conductance_per_speed"),
        )

        self.ambient_C = c("environment.ambient_temp_C")
        self.derate = (
            c("engine.temp_limit_C"),
            c("engine.derate_slope_pK"),
            c("engine.derate_floor"),
        )
        self.engine_capacity_JpK = c("engine.thermal_capacity_JpK")
        self._coolant_fraction = c("engine.coolant_heat_fraction")
        self._cooling_per_speed = (
            c("cooling.conductance_per_area_speed")
            * car.cooling.radiator_area_m2
            * math.sqrt(car.cooling.inlet_area_m2 / c("cooling.inlet_ref_area_m2"))
        )
        self._min_air_speed = c("cooling.min_air_speed_mps")
        self._tyre_heat_fraction = c("tire.heat_fraction")
        self.tyre_capacity_JpK = c("tire.thermal_capacity_JpK")
        self._tyre_conductance = (
            c("tire.conductance_base_WpK"),
            c("tire.conductance_per_speed"),
        )

        self.ers_capacity_J = car.power_unit.ers_capacity_J
        self.ers_power_W = car.power_unit.ers_power_W
        self.regen_efficiency = c("ers.regen_efficiency")

    # Mass

    def _disc_mass_kg(self) -> float:
        c = self.calibration.value
        material = "carbon" if self.car.brakes.material == "carbon_carbon" else "steel"
        area = math.pi * self.car.brakes.disc_diameter_m**2 / 4
        return (
            c(f"brake.{material}_density_kgpm3")
            * c("brake.disc_thickness_m")
            * c("brake.disc_annulus_fraction")
            * area
        )

    def _masses(self) -> list[tuple[float, float, float]]:
        """(mass, x as a fraction of the wheelbase from the front axle, height)."""
        c = self.calibration.value
        car = self.car
        unit = car.power_unit

        def at(mass: float, part: str) -> tuple[float, float, float]:
            return mass, c(f"position.{part}_x_frac"), c(f"position.{part}_height_m")

        engine = (
            c("mass.engine_base_kg")
            + c("mass.engine_per_cylinder_kg") * unit.cylinders
            + c("mass.engine_per_displacement_kgpm3") * unit.displacement_m3
        )
        if unit.aspiration == "turbo":
            engine += c("mass.turbo_kg")
        wing_density = c("mass.wing_per_area_element_kgpm2")
        front_wing, rear_wing = car.aero.front_wing, car.aero.rear_wing
        radius = car.tires.rolling_radius_m
        wheel = c("mass.wheel_kg") + c("mass.tyre_per_width_kgpm") * car.tires.width_m
        brake = self._disc_mass_kg() + c("brake.caliper_mass_kg")

        return [
            at(c("mass.driver_kg"), "driver"),
            at(c(f"mass.monocoque_{car.chassis.monocoque_material}_kg"), "monocoque"),
            at(engine, "engine"),
            at(unit.ers_power_W / c("ers.motor_power_density_Wpkg"), "ers_motor"),
            at(unit.ers_capacity_J / c("ers.battery_energy_density_Jpkg"), "ers_battery"),
            at(c("mass.gearbox_kg"), "gearbox"),
            at(
                car.cooling.radiator_area_m2
                * c("cooling.radiator_mass_per_area_kgpm2"),
                "radiator",
            ),
            at(wing_density * front_wing.area_m2 * front_wing.elements, "front_wing"),
            at(wing_density * rear_wing.area_m2 * rear_wing.elements, "rear_wing"),
            at(c("mass.bodywork_floor_kg"), "bodywork"),
            at(c("mass.systems_kg"), "systems"),
            at(self.fuel_mass_kg, "fuel"),
            (
                c("mass.suspension_kg"),
                c("position.suspension_x_frac"),
                c(f"position.suspension_{car.chassis.suspension_type}_height_m"),
            ),
            (4 * (wheel + brake), 0.5, radius),
            (car.weight.ballast_mass_kg, car.weight.ballast_x_frac,
             car.weight.ballast_height_m),
        ]

    # Heat

    def derate_factor(self, engine_temp_C: float) -> float:
        return power_derate_factor(engine_temp_C, *self.derate)

    def brake_fade_factor(self, brake_temp_C: float) -> float:
        return power_derate_factor(brake_temp_C, *self.brake_fade)

    def engine_heat_W(self, state: State) -> float:
        fuel_power = state.throttle * state.engine_power_W / self.engine.efficiency
        return self._coolant_fraction * fuel_power + state.friction_power_W

    def engine_conductance_WpK(self, v_mps: float) -> float:
        return self._cooling_per_speed * max(v_mps, self._min_air_speed)

    def tyre_heat_W(self, force_N: float, load_N: float, v_mps: float) -> float:
        """Heat into the tyres of one axle: from its force, and from rolling."""
        # Everything the rolling resistance takes stays in the tyre.
        rolling = self.rolling_resistance * load_N
        return (self._tyre_heat_fraction * force_N + rolling) * v_mps

    def tyre_conductance_WpK(self, v_mps: float) -> float:
        base, per_speed = self._tyre_conductance
        return base + per_speed * v_mps

    def disc_heats_W(self, state: State, v_mps: float) -> tuple[float, float]:
        """Heat into one front and one rear disc. Regeneration spares the rear."""
        bias = self.car.brakes.bias_front
        front = state.brake_force_N * bias * v_mps
        rear = state.brake_force_N * (1 - bias) * v_mps
        rear -= state.regen_W / self.regen_efficiency
        return front / 2, max(0.0, rear) / 2

    def disc_conductance_WpK(self, v_mps: float) -> float:
        base, per_speed = self._brake_conductance
        return base + per_speed * v_mps
