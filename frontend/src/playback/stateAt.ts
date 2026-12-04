/** One moment of a result, read from its samples (docs/decisions/0009 3).
 *
 * A sample holds the position and temperatures at a node, and the gear, pedals
 * and drive state of the segment that starts there. The first are interpolated;
 * the second are held, so that no moment shows throttle and brake together.
 */
import type { CornerResult, LapResult, StraightResult, TimeSeries } from "../api/types";
import { clamp, indexAtOrBefore } from "./series";

export type SampledResult = LapResult | StraightResult | CornerResult;

const INTERPOLATED = [
  "s_m",
  "x_m",
  "y_m",
  "v_mps",
  "tire_temp_front_C",
  "tire_temp_rear_C",
  "engine_temp_C",
  "brake_temp_C",
] as const;

const HELD = ["gear", "throttle", "brake", "drive_state"] as const;

export type Moment = Record<
  (typeof INTERPOLATED)[number] | (typeof HELD)[number] | "t_s",
  number
>;

export function stateAt(result: SampledResult, t_s: number): Moment {
  const samples: TimeSeries | undefined = result.samples;
  if (!samples) throw new Error("這種結果沒有時間序列");
  const times = samples.t_s;
  const at = clamp(t_s, times[0], times[times.length - 1]);
  const i = indexAtOrBefore(times, at);
  const j = Math.min(i + 1, times.length - 1);
  const share = i === j ? 0 : (at - times[i]) / (times[j] - times[i]);

  const moment = { t_s: at } as Moment;
  for (const name of INTERPOLATED) {
    moment[name] = samples[name][i] + (samples[name][j] - samples[name][i]) * share;
  }
  for (const name of HELD) moment[name] = samples[name][i];
  return moment;
}
