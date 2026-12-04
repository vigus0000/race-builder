// Reading a moment out of a result, and finding it on the track.
import { expect, test } from "vitest";

import { load } from "./designer_helpers";
import { COMPOSITE, fixtureLap, SQUARE } from "./playback_helpers";

const stateAtOf = async () => (await load("../src/playback/stateAt")).stateAt;
const trackModule = () => load("../src/playback/track");

test("position, speed and temperatures are interpolated in time", async () => {
  const stateAt = await stateAtOf();

  const moment = stateAt(fixtureLap(), 0.5);

  expect(moment).toMatchObject({
    t_s: 0.5,
    s_m: 10,
    x_m: 6,
    y_m: 2.5,
    v_mps: 25,
    tire_temp_front_C: 65,
    tire_temp_rear_C: 72.5,
    engine_temp_C: 95,
    brake_temp_C: 200,
  });
});

test("gear, pedals and drive state are those of the segment being driven", async () => {
  const stateAt = await stateAtOf();

  expect(stateAt(fixtureLap(), 1.9)).toMatchObject({
    gear: 4,
    throttle: 0.8,
    brake: 0,
    drive_state: 1,
  });
  expect(stateAt(fixtureLap(), 2)).toMatchObject({
    gear: 3,
    throttle: 0,
    brake: 1,
    drive_state: 2,
  });
});

test("a sample time gives that sample", async () => {
  const stateAt = await stateAtOf();

  expect(stateAt(fixtureLap(), 1)).toMatchObject({ s_m: 20, v_mps: 30, gear: 4 });
});

test("times outside the result stay at its ends", async () => {
  const stateAt = await stateAtOf();

  expect(stateAt(fixtureLap(), -5)).toMatchObject({ t_s: 0, s_m: 0, v_mps: 20, gear: 3 });
  expect(stateAt(fixtureLap(), 99)).toMatchObject({
    t_s: 3,
    s_m: 70,
    v_mps: 20,
    drive_state: 0,
  });
});

test("reading a moment changes nothing", async () => {
  const stateAt = await stateAtOf();
  const result = fixtureLap();

  stateAt(result, 1.5);

  expect(result).toEqual(fixtureLap());
});

test("the track length counts the closing segment", async () => {
  const { trackLength } = await trackModule();

  expect(trackLength(SQUARE)).toBe(40);
});

test.each([
  [0, 0, 0],
  [5, 5, 0],
  [15, 10, 5],
  [20, 10, 10],
  [35, 0, 5],
])("distance %s m is at (%s, %s)", async (s, x, y) => {
  const { positionAt } = await trackModule();

  expect(positionAt(SQUARE, s)).toEqual({ x_m: x, y_m: y });
});

test.each([
  [40, 0, 0],
  [45, 5, 0],
  [95, 10, 5],
  [-5, 0, 5],
])("a closed track repeats: %s m is at (%s, %s)", async (s, x, y) => {
  const { positionAt } = await trackModule();

  expect(positionAt(SQUARE, s)).toEqual({ x_m: x, y_m: y });
});

test("a seed track's sample distances give its sample positions", async () => {
  const { positionAt, trackLength } = await trackModule();
  const n = COMPOSITE.x_m.length;

  expect(trackLength(COMPOSITE)).toBeCloseTo(n * COMPOSITE.ds_m, 9);
  for (const i of [0, 1, 500, n - 1]) {
    const point = positionAt(COMPOSITE, i * COMPOSITE.ds_m);
    expect(point.x_m).toBeCloseTo(COMPOSITE.x_m[i], 9);
    expect(point.y_m).toBeCloseTo(COMPOSITE.y_m[i], 9);
  }
});
