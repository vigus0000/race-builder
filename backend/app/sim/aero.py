"""Aerodynamics: speed squared, wings, floor and ride height (docs/physics.md)."""

from app.schemas.car import CarSpec
from app.sim.calibration import Calibration


def aero_force_N(
    air_density_kgpm3: float, v_mps: float, coefficient_area_m2: float
) -> float:
    return 0.5 * air_density_kgpm3 * v_mps * v_mps * coefficient_area_m2


class Aero:
    """The aerodynamic package of one car."""

    def __init__(self, car: CarSpec, calibration: Calibration):
        c = calibration.value
        self.density = c("environment.air_density_kgpm3")
        cl_zero = c("aero.wing_cl_zero")
        cl_slope = c("aero.wing_cl_per_deg")
        element_gain = c("aero.wing_element_gain")
        cd_zero = c("aero.wing_cd_zero")
        induced = c("aero.wing_induced_factor")

        wings = []
        for wing in (car.aero.front_wing, car.aero.rear_wing):
            cla = (
                wing.area_m2
                * (cl_zero + cl_slope * wing.angle_deg)
                * (1.0 + element_gain * (wing.elements - 1))
            )
            cda = wing.area_m2 * cd_zero + induced * cla * cla / wing.area_m2
            wings.append((cla, cda))
        (self.front_cla, front_cda), (self.rear_cla, rear_cda) = wings

        self.floor_cla = c("aero.floor_cla_base_m2") + c(
            "aero.floor_cla_per_deg_m2"
        ) * car.aero.diffuser_angle_deg
        self.floor_lift_to_drag = c("aero.floor_lift_to_drag")
        self.floor_front = c("aero.floor_front_fraction")
        self.fixed_cda = (
            front_cda
            + rear_cda
            + c("aero.body_cd") * car.aero.frontal_area_m2
            + c("cooling.radiator_drag_coefficient") * car.cooling.radiator_area_m2
            + c("cooling.inlet_drag_coefficient") * car.cooling.inlet_area_m2
        )

        self.ref_height = c("aero.ride_ref_height_m")
        self.height_gain = c("aero.ride_gain_pm")
        self.stall_height = c("aero.ride_stall_height_m")
        self.stall_loss = c("aero.ride_stall_loss_pm")
        self.static_height = (
            car.aero.ride_height_front_m + car.aero.ride_height_rear_m
        ) / 2
        # Two springs per axle: heave per newton of mean ride height.
        self.front_compliance = 1.0 / (4 * car.chassis.spring_rate_front_Npm)
        self.rear_compliance = 1.0 / (4 * car.chassis.spring_rate_rear_Npm)

    def floor_factor(self, height_m: float) -> float:
        gain = 1.0 + self.height_gain * (
            self.ref_height - max(height_m, self.stall_height)
        )
        if height_m < self.stall_height:
            gain *= max(0.0, 1.0 - self.stall_loss * (self.stall_height - height_m))
        return max(0.0, gain)

    def ride_height_m(self, v_mps: float) -> float:
        """Mean ride height where spring heave and downforce agree.

        Downforce is linear in the floor factor, and the floor factor is linear
        in height on each side of the stall height, so each side has a closed form.
        """
        q = 0.5 * self.density * v_mps * v_mps
        wings = q * (
            self.front_cla * self.front_compliance
            + self.rear_cla * self.rear_compliance
        )
        floor = (
            q
            * self.floor_cla
            * (
                self.floor_front * self.front_compliance
                + (1.0 - self.floor_front) * self.rear_compliance
            )
        )
        start = self.static_height - wings

        # Above the stall height: factor = 1 + gain * (ref - h).
        slope = floor * self.height_gain
        if slope < 1.0:
            height = (start - floor * (1.0 + self.height_gain * self.ref_height)) / (
                1.0 - slope
            )
            if height >= self.stall_height:
                return height

        # Below it: factor = at_stall * (1 - loss * (stall - h)).
        at_stall = 1.0 + self.height_gain * (self.ref_height - self.stall_height)
        height = (
            start - floor * at_stall * (1.0 - self.stall_loss * self.stall_height)
        ) / (1.0 + floor * at_stall * self.stall_loss)
        return min(max(height, 0.0), self.stall_height)

    def forces_N(self, v_mps: float) -> tuple[float, float, float]:
        """Front downforce, rear downforce and drag."""
        floor = self.floor_cla * self.floor_factor(self.ride_height_m(v_mps))
        q = 0.5 * self.density * v_mps * v_mps
        front = q * (self.front_cla + self.floor_front * floor)
        rear = q * (self.rear_cla + (1.0 - self.floor_front) * floor)
        drag = q * (self.fixed_cda + floor / self.floor_lift_to_drag)
        return front, rear, drag
