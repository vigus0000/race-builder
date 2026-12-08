/** Chinese names for the codes of a result. */
import type { Warning } from "../api/types";

/** Indexed by drive_state. */
export const DRIVE_STATES = ["滑行", "加速", "煞車", "滑移"];

export const WARNING_LABELS: Record<Warning["code"], string> = {
  engine_overtemp: "引擎超溫",
  tire_overtemp: "輪胎過熱",
  tire_cold: "胎溫過低",
  brake_fade: "煞車熱衰退",
  power_derate: "超溫降功率",
  ers_depleted: "ERS 電量耗盡",
  traction_limited: "牽引力受限",
  reliability_low: "可靠度過低",
  vehicle_damage: "車輛受損",
  retired: "退賽",
  tyre_wear: "輪胎撐不到換胎",
  not_converged: "熱計算未收斂，結果僅供參考",
};

export const TEMPERATURES = [
  { key: "tire_temp_front_C", label: "前胎" },
  { key: "tire_temp_rear_C", label: "後胎" },
  { key: "engine_temp_C", label: "引擎" },
  { key: "brake_temp_C", label: "煞車" },
] as const;

export type TemperatureKey = (typeof TEMPERATURES)[number]["key"];
