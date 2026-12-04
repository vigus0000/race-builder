/** Where two results of the same track differ most, from their sample times. */
import type { TimeSeries } from "../api/types";
import { interpolate } from "./series";
import type { SampledResult } from "./stateAt";

/** The length of the stretch that is compared (docs/decisions/0009 6). */
export const WINDOW_M = 200;

const SAME_S = 0.001;

export interface Difference {
  start_s_m: number;
  end_s_m: number;
  /** Time the car takes there minus the ghost's: negative where the car is faster. */
  time_s: number;
}

export function timeAt(samples: TimeSeries, s_m: number): number {
  return interpolate(samples.s_m, samples.t_s, s_m);
}

export function largestDifference(
  car: SampledResult,
  ghost: SampledResult,
  window_m = WINDOW_M,
): Difference | null {
  const a = car.samples;
  const b = ghost.samples;
  const length = Math.min(a.s_m[a.s_m.length - 1], b.s_m[b.s_m.length - 1]);
  const window = Math.min(window_m, length);
  const lead = (s_m: number) => timeAt(a, s_m) - timeAt(b, s_m);

  // Time is linear between samples, so an extreme has one end on a sample.
  const starts = [0, length - window];
  for (const s of [...a.s_m, ...b.s_m]) starts.push(s, s - window);

  let best: Difference | null = null;
  for (const start of starts.sort((p, q) => p - q)) {
    if (start < 0 || start > length - window) continue;
    const time_s = lead(start + window) - lead(start);
    if (Math.abs(time_s) > Math.abs(best?.time_s ?? SAME_S) + 1e-9) {
      best = { start_s_m: start, end_s_m: start + window, time_s };
    }
  }
  return best;
}
