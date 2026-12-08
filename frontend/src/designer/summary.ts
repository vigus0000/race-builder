/** The estimate in words: the lap first, then what got better and what worse. */
import type { EstimateResult, Metrics } from "../api/types";
import { deltaRows, type Tone } from "./delta";

export interface Headline {
  text: string;
  tone: Tone;
  /** The difference is smaller than the estimate can be wrong by. */
  unsure: boolean;
}

export function headline(estimate: EstimateResult, baseName: string): Headline {
  const shown = estimate.delta.lap_time_s.toFixed(3);
  const delta = Number(shown);
  if (delta === 0) return { text: `和${baseName}一樣快`, tone: "same", unsure: false };
  const margin = (estimate.uncertainty_pct / 100) * estimate.current.lap_time_s;
  const faster = delta < 0;
  return {
    text: `比${baseName}${faster ? "快" : "慢"} ${Math.abs(delta).toFixed(3)} s`,
    tone: faster ? "better" : "worse",
    unsure: Math.abs(delta) < margin,
  };
}

export function changes(estimate: EstimateResult): { better: string[]; worse: string[] } {
  const rows = deltaRows(estimate);
  const named = (tone: Tone) => rows.filter((row) => row.tone === tone).map((row) => row.label);
  return { better: named("better"), worse: named("worse") };
}

export const GROUPS: { title: string; keys: (keyof Metrics)[] }[] = [
  { title: "速度", keys: ["lap_time_s", "v_max_mps", "ay_max_g", "brake_dist_300_0_m"] },
  { title: "溫度與耐用", keys: ["tire_temp_max_C", "engine_temp_max_C", "reliability_index"] },
  {
    title: "車身數據",
    keys: ["downforce_ref_N", "drag_ref_N", "total_mass_kg", "peak_power_W"],
  },
];

export const GLOSS: Record<keyof Metrics, string> = {
  lap_time_s: "跑一圈的時間，越短越好",
  v_max_mps: "這一圈跑到的最快速度",
  ay_max_g: "過彎抓地力，越大彎可以過得越快",
  brake_dist_300_0_m: "從時速 300 公里煞到停的距離",
  tire_temp_max_C: "太低或太高都會失去抓地力",
  engine_temp_max_C: "過熱會降功率並增加故障",
  reliability_index: "完賽機率，1 表示不會故障",
  downforce_ref_N: "把車壓向地面的力，幫助過彎",
  drag_ref_N: "空氣阻力，越大直線越慢",
  total_mass_kg: "含車手與燃油的重量",
  peak_power_W: "引擎與電力合計的最大輸出",
};
