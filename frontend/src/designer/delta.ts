/** How the difference from the baseline car is shown (docs/decisions/0008 6.3). */
import type { EstimateResult, Metrics } from "../api/types";

export type Tone = "better" | "worse" | "same" | "neutral";

export interface DeltaRow {
  key: keyof Metrics;
  label: string;
  unit: string;
  current: string;
  /** The signed difference, rounded to the digits shown. */
  text: string;
  tone: Tone;
}

interface Metric {
  key: keyof Metrics;
  label: string;
  unit: string;
  digits: number;
  /** The sign of a good difference; 0 when neither direction is better. */
  good: -1 | 0 | 1;
  /** Factor from SI to the shown unit. */
  scale?: number;
}

const METRICS: Metric[] = [
  { key: "lap_time_s", label: "圈速", unit: "s", digits: 3, good: -1 },
  { key: "v_max_mps", label: "最高速", unit: "m/s", digits: 1, good: 1 },
  { key: "ay_max_g", label: "側向 G", unit: "g", digits: 2, good: 1 },
  { key: "brake_dist_300_0_m", label: "300→0 煞車距離", unit: "m", digits: 1, good: -1 },
  { key: "tire_temp_max_C", label: "最高胎溫", unit: "°C", digits: 1, good: 0 },
  { key: "engine_temp_max_C", label: "最高引擎溫度", unit: "°C", digits: 1, good: -1 },
  { key: "reliability_index", label: "可靠度", unit: "", digits: 3, good: 1 },
  { key: "downforce_ref_N", label: "下壓力", unit: "N", digits: 0, good: 1 },
  { key: "drag_ref_N", label: "阻力", unit: "N", digits: 0, good: -1 },
  { key: "total_mass_kg", label: "總質量", unit: "kg", digits: 1, good: -1 },
  { key: "peak_power_W", label: "峰值功率", unit: "kW", digits: 1, good: 1, scale: 0.001 },
];

function toRow(metric: Metric, estimate: EstimateResult): DeltaRow {
  const { key, label, unit, digits, good, scale = 1 } = metric;
  const shown = (estimate.delta[key] * scale).toFixed(digits);
  const difference = Number(shown);
  let text = "0";
  let tone: Tone = "same";
  if (difference !== 0) {
    text = difference > 0 ? `+${shown}` : shown;
    if (good === 0) tone = "neutral";
    else tone = Math.sign(difference) === good ? "better" : "worse";
  }
  const current = (estimate.current[key] * scale).toFixed(digits);
  return { key, label, unit, current, text, tone };
}

export function deltaRows(estimate: EstimateResult): DeltaRow[] {
  return METRICS.map((metric) => toRow(metric, estimate));
}

export function mainCostLabel(estimate: EstimateResult): string | null {
  const name = estimate.main_cost;
  if (name === null) return null;
  return METRICS.find((m) => m.key === name)?.label ?? name;
}
