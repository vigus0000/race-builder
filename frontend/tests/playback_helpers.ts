/** Shared data for the playback tests (docs/decisions/0009). The laps here are
 * made up so that every expected number can be worked out by hand.
 */
import lapFixture from "../../shared/fixtures/results/lap.json";
import composite from "../../shared/fixtures/tracks/composite.json";

export function fixtureLap(): any {
  return structuredClone(lapFixture);
}

export const COMPOSITE: any = composite;

/** A closed square of side 10 m, four samples 10 m apart. */
export const SQUARE: any = {
  schema_version: 1,
  slug: "composite",
  name: "方形",
  source: "original",
  downforce_class: "mid",
  closed: true,
  ds_m: 10,
  x_m: [0, 10, 10, 0],
  y_m: [0, 0, 10, 10],
  curvature_1pm: [0, 0, 0, 0],
  grade: [0, 0, 0, 0],
  bank_rad: [0, 0, 0, 0],
  friction_scale: [1, 1, 1, 1],
  sectors: [
    { name: "S1", start_s_m: 0 },
    { name: "S2", start_s_m: 20 },
  ],
};

/** A lap result. s_m and t_s are required; every other series defaults to a
 * constant, so a test only writes what it looks at.
 */
export function makeLap(samples: Record<string, number[]>, extra: object = {}): any {
  const lap = fixtureLap();
  const n = samples.s_m.length;
  const constant = (value: number) => Array<number>(n).fill(value);
  const series: Record<string, number[]> = {};
  for (const name of Object.keys(lap.samples)) series[name] = constant(0);
  Object.assign(series, {
    v_mps: constant(20),
    gear: constant(3),
    tire_temp_front_C: constant(80),
    tire_temp_rear_C: constant(85),
    engine_temp_C: constant(100),
    brake_temp_C: constant(300),
    drive_state: constant(1),
    ...samples,
  });
  const last = series.t_s[n - 1];
  return {
    ...lap,
    track_slug: "composite",
    lap_time_s: last,
    sector_times_s: [last / 2, last / 2],
    samples: series,
    ...extra,
  };
}

/** Once round the square, one second per side. */
export function squareLap(samples: Record<string, number[]> = {}, extra: object = {}): any {
  return makeLap(
    {
      s_m: [0, 10, 20, 30, 40],
      t_s: [0, 1, 2, 3, 4],
      v_mps: [20, 30, 25, 22, 20],
      gear: [3, 4, 3, 2, 3],
      drive_state: [1, 2, 3, 0, 1],
      ...samples,
    },
    extra,
  );
}
