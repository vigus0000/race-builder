/** Units that read well on screen. The design itself stays in SI. */
import { fieldLabel, OPTION_LABELS } from "./labels";

/** Path: factor from SI to the shown unit, and that unit. */
const SHOWN: Record<string, [number, string]> = {
  "power_unit.displacement_m3": [1000, "L"],
  "power_unit.ers_capacity_J": [1e-6, "MJ"],
  "power_unit.ers_power_W": [1e-3, "kW"],
  "aero.ride_height_front_m": [1000, "mm"],
  "aero.ride_height_rear_m": [1000, "mm"],
  "chassis.spring_rate_front_Npm": [1e-3, "kN/m"],
  "chassis.spring_rate_rear_Npm": [1e-3, "kN/m"],
  "chassis.damper_rate_front_Nspm": [1e-3, "kN·s/m"],
  "chassis.damper_rate_rear_Nspm": [1e-3, "kN·s/m"],
  "chassis.arb_front_Nm_per_rad": [1e-3, "kN·m/rad"],
  "chassis.arb_rear_Nm_per_rad": [1e-3, "kN·m/rad"],
  "tires.width_m": [1000, "mm"],
  "tires.rolling_radius_m": [1000, "mm"],
  "brakes.disc_diameter_m": [1000, "mm"],
  "brakes.bias_front": [100, "%"],
  "weight.ballast_x_frac": [100, "%"],
};

/** Units written right after the number. */
const ATTACHED = ["°", "%"];

/** Drops the binary tail a conversion leaves, such as 1.6000000000000003. */
export function tidy(value: number): number {
  return Number(value.toPrecision(12));
}

export function shownUnit(path: string): string {
  const unit = SHOWN[path]?.[1] ?? fieldLabel(path).unit ?? "";
  return unit === "deg" ? "°" : unit;
}

/** A stored value as the text of the box beside the slider. */
export function shownValue(path: string, stored: number): string {
  return String(tidy(stored * (SHOWN[path]?.[0] ?? 1)));
}

/** What was typed, as the stored value. Unreadable text is passed on as it is. */
export function storedValue(path: string, shown: string): string {
  const number = Number(shown);
  if (shown.trim() === "" || !Number.isFinite(number)) return shown;
  return String(tidy(number / (SHOWN[path]?.[0] ?? 1)));
}

export function describeValue(path: string, value: unknown): string {
  if (typeof value !== "number") return OPTION_LABELS[String(value)] ?? String(value);
  const unit = shownUnit(path);
  const space = unit === "" || ATTACHED.includes(unit) ? "" : " ";
  return `${shownValue(path, value)}${space}${unit}`;
}
