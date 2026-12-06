"""Collect time series samples and derive warnings from them."""

from app.schemas.result import TimeSeries, Warning
from app.sim.constants import G_MPS2
from app.sim.model import State
from app.sim.vehicle import Vehicle

_LIMIT_USAGE = 0.98
_PEDAL_THRESHOLD = 0.01
COAST, ACCELERATE, BRAKE, LIMIT = 0, 1, 2, 3


def _drive_state(state: State) -> int:
    if state.lateral_usage > _LIMIT_USAGE:
        return LIMIT
    if state.brake > _PEDAL_THRESHOLD:
        return BRAKE
    if state.throttle > _PEDAL_THRESHOLD:
        return ACCELERATE
    return COAST


class Recorder:
    def __init__(self, vehicle: Vehicle):
        self.vehicle = vehicle
        self.columns = {name: [] for name in TimeSeries.model_fields}
        self._first = {}  # warning code -> (position, severity)
        band = vehicle.calibration.value("tire.temp_warning_band_C")
        self._tyre_hot = vehicle.tyre["temp_opt_C"] + band
        self._tyre_cold = vehicle.tyre["temp_opt_C"] - band
        self._engine_fail = vehicle.calibration.value("reliability.engine_temp_limit_C")

    def add(
        self,
        s: float,
        t: float,
        x: float,
        y: float,
        v: float,
        ay_mps2: float,
        state: State,
        tyre_front_C: float,
        tyre_rear_C: float,
        engine_C: float,
        brake_C: float,
        ers_soc: float,
        ers_limited: bool = False,
    ) -> None:
        values = {
            "s_m": s,
            "t_s": t,
            "x_m": x,
            "y_m": y,
            "v_mps": v,
            "gear": state.gear,
            "rpm": state.rpm,
            "throttle": state.throttle,
            "brake": state.brake,
            "ax_g": state.ax_mps2 / G_MPS2,
            "ay_g": ay_mps2 / G_MPS2,
            "fz_front_N": state.fz_front_N,
            "fz_rear_N": state.fz_rear_N,
            "tire_temp_front_C": tyre_front_C,
            "tire_temp_rear_C": tyre_rear_C,
            "engine_temp_C": engine_C,
            "brake_temp_C": brake_C,
            "ers_soc": ers_soc,
            "drive_state": _drive_state(state),
        }
        for name, value in values.items():
            self.columns[name].append(value)
        self._check(s, state, tyre_front_C, tyre_rear_C, engine_C, brake_C, ers_limited)

    def _warn(self, code: str, s: float | None, severity: str) -> None:
        self._first.setdefault(code, (s, severity))

    def _check(self, s, state, tyre_front, tyre_rear, engine, brake, ers_limited):
        vehicle = self.vehicle
        if engine > vehicle.derate[0]:
            severity = "critical" if engine > self._engine_fail else "warn"
            self._warn("engine_overtemp", s, severity)
        if vehicle.derate_factor(engine) < 1:
            self._warn("power_derate", s, "warn")
        if max(tyre_front, tyre_rear) > self._tyre_hot:
            self._warn("tire_overtemp", s, "warn")
        if min(tyre_front, tyre_rear) < self._tyre_cold:
            self._warn("tire_cold", s, "info")
        if vehicle.brake_fade_factor(brake) < 1:
            self._warn("brake_fade", s, "warn")
        if state.traction_limited:
            self._warn("traction_limited", s, "info")
        if ers_limited:
            self._warn("ers_depleted", s, "info")

    def series(self) -> TimeSeries:
        return TimeSeries(**self.columns)

    def warnings(self) -> list[Warning]:
        return [
            Warning(code=code, at_s_m=position, severity=severity)
            for code, (position, severity) in self._first.items()
        ]
