// The car as plain data: sizes, vertices and triangles (docs/decisions/0011).
// Axes: x forward, y left, z up, in metres; the ground is z = 0 and the middle
// of the wheelbase is x = 0.
import { expect, test } from "vitest";

import { exampleCar, load } from "./designer_helpers";

const SOURCE = import.meta.glob("../src/render3d/geometry.ts", {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;

async function build(changes: (car: any) => void = () => {}) {
  const { buildCarGeometry } = await load("../src/render3d/geometry");
  const car = await exampleCar();
  changes(car);
  const geometry: any = buildCarGeometry(car);
  const part = (name: string) => {
    const found = geometry.parts.filter((p: any) => p.name === name);
    expect(found, name).toHaveLength(1);
    return found[0];
  };
  const named = (prefix: string) =>
    geometry.parts.filter((p: any) => p.name.startsWith(prefix));
  return { car, geometry, part, named };
}

function points(part: any): number[][] {
  const out: number[][] = [];
  for (let i = 0; i < part.positions.length; i += 3) out.push(part.positions.slice(i, i + 3));
  return out;
}

function extent(part: any, axis: number) {
  const values = points(part).map((p) => p[axis]);
  const min = Math.min(...values);
  const max = Math.max(...values);
  return { min, max, size: max - min, middle: (min + max) / 2 };
}

/** The pitch of a flat box, from its four front-most and four rear-most corners. */
function pitchDeg(part: any): number {
  const sorted = points(part).sort((a, b) => a[0] - b[0]);
  const mean = (list: number[][], axis: number) =>
    list.reduce((sum, p) => sum + p[axis], 0) / list.length;
  const rear = sorted.slice(0, 4);
  const front = sorted.slice(-4);
  return (Math.atan2(mean(rear, 2) - mean(front, 2), mean(front, 0) - mean(rear, 0)) * 180) / Math.PI;
}

test("the geometry module does not depend on Three.js", () => {
  const source = Object.values(SOURCE);

  expect(source).toHaveLength(1);
  expect(source[0]).not.toMatch(/from\s+["']three/);
});

test("every part is a sound triangle mesh with its own name", async () => {
  const { geometry } = await build();

  const names = geometry.parts.map((p: any) => p.name);
  expect(new Set(names).size).toBe(names.length);
  for (const p of geometry.parts) {
    const vertices = p.positions.length / 3;
    expect(Number.isInteger(vertices), p.name).toBe(true);
    expect(p.indices.length % 3, p.name).toBe(0);
    expect(p.indices.length, p.name).toBeGreaterThan(0);
    expect(p.positions.every(Number.isFinite), p.name).toBe(true);
    expect(p.indices.every((i: number) => Number.isInteger(i) && i >= 0 && i < vertices), p.name).toBe(true);
    if (p.uvs) expect(p.uvs.length, p.name).toBe(2 * vertices);
  }
});

test("the data is plain, the same every time, and the car is left alone", async () => {
  const { buildCarGeometry } = await load("../src/render3d/geometry");
  const car = await exampleCar();

  const first = buildCarGeometry(car);

  expect(JSON.parse(JSON.stringify(first))).toEqual(first);
  expect(buildCarGeometry(car)).toEqual(first);
  expect(car).toEqual(await exampleCar());
});

test("the wheels sit at the wheelbase and tracks, at the tyre's size", async () => {
  const { car, part } = await build();
  const { wheelbase_m, track_front_m, track_rear_m } = car.chassis;
  const { width_m, rolling_radius_m } = car.tires;

  for (const [name, x, y] of [
    ["wheel-front-left", wheelbase_m / 2, track_front_m / 2],
    ["wheel-front-right", wheelbase_m / 2, -track_front_m / 2],
    ["wheel-rear-left", -wheelbase_m / 2, track_rear_m / 2],
    ["wheel-rear-right", -wheelbase_m / 2, -track_rear_m / 2],
  ] as const) {
    const wheel = part(name);
    expect(extent(wheel, 0).middle).toBeCloseTo(x, 9);
    expect(extent(wheel, 1).middle).toBeCloseTo(y, 9);
    expect(extent(wheel, 1).size).toBeCloseTo(width_m, 9);
    expect(extent(wheel, 2).min).toBeCloseTo(0, 9);
    expect(extent(wheel, 2).max).toBeCloseTo(2 * rolling_radius_m, 9);
  }
});

test("a longer wheelbase moves both axles and what hangs from them", async () => {
  const short = await build((car) => (car.chassis.wheelbase_m = 3.0));
  const long = await build((car) => (car.chassis.wheelbase_m = 4.0));

  const moved = (name: string) =>
    extent(long.part(name), 0).middle - extent(short.part(name), 0).middle;
  expect(moved("wheel-front-left")).toBeCloseTo(0.5, 9);
  expect(moved("wheel-rear-left")).toBeCloseTo(-0.5, 9);
  expect(moved("front-wing-1")).toBeCloseTo(0.5, 9);
  expect(moved("rear-wing-1")).toBeCloseTo(-0.5, 9);
  expect(long.geometry.dimensions.wheelbase_m).toBe(4.0);
});

test("the front track moves only the front wheels", async () => {
  const narrow = await build((car) => (car.chassis.track_front_m = 1.4));
  const wide = await build((car) => (car.chassis.track_front_m = 2.0));

  expect(extent(wide.part("wheel-front-left"), 1).middle).toBeCloseTo(1.0, 9);
  expect(extent(narrow.part("wheel-front-left"), 1).middle).toBeCloseTo(0.7, 9);
  expect(wide.part("wheel-rear-left")).toEqual(narrow.part("wheel-rear-left"));
});

test.each(["front", "rear"])("the %s wing is as wide and deep as its area says", async (end) => {
  const key = `${end}_wing`;
  const small = await build((car) => (car.aero[key].area_m2 = 0.3));
  const large = await build((car) => (car.aero[key].area_m2 = 0.9));

  for (const [{ geometry, part }, area] of [
    [small, 0.3],
    [large, 0.9],
  ] as const) {
    const wing = geometry.dimensions[key];
    expect(wing.span_m * wing.chord_m).toBeCloseTo(area, 9);
    expect(extent(part(`${end}-wing-1`), 1).size).toBeCloseTo(wing.span_m, 9);
  }
  expect(large.geometry.dimensions[key].span_m).toBeGreaterThan(
    small.geometry.dimensions[key].span_m,
  );
});

test("a very large wing is no wider than the car", async () => {
  const { car, geometry } = await build((c) => (c.aero.front_wing.area_m2 = 1.5));

  const widest = car.chassis.track_front_m + car.tires.width_m;
  expect(geometry.dimensions.front_wing.span_m).toBeCloseTo(widest, 9);
  expect(geometry.dimensions.front_wing.chord_m).toBeCloseTo(1.5 / widest, 9);
});

test.each([
  ["front", 5],
  ["front", 30],
  ["rear", 10],
  ["rear", 45],
] as const)("the %s wing's first element is pitched at %s degrees", async (end, angle) => {
  const { geometry, part } = await build((car) => (car.aero[`${end}_wing`].angle_deg = angle));

  expect(geometry.dimensions[`${end}_wing`].angle_deg).toBe(angle);
  expect(pitchDeg(part(`${end}-wing-1`))).toBeCloseTo(angle, 6);
});

test.each(["front", "rear"])("the %s wing has one part per element", async (end) => {
  for (const elements of [1, 3, 5]) {
    const { named } = await build((car) => (car.aero[`${end}_wing`].elements = elements));

    const wings = named(`${end}-wing-`).filter((p: any) => /-wing-\d+$/.test(p.name));
    expect(wings).toHaveLength(elements);
  }
});

test("the floor is as high as the ride heights", async () => {
  const { part } = await build((car) => {
    car.aero.ride_height_front_m = 0.04;
    car.aero.ride_height_rear_m = 0.12;
  });

  const floor = points(part("floor"));
  const front = Math.max(...floor.map((p) => p[0]));
  const rear = Math.min(...floor.map((p) => p[0]));
  const lowest = (x: number) => Math.min(...floor.filter((p) => p[0] === x).map((p) => p[2]));
  expect(lowest(front)).toBeCloseTo(0.04, 9);
  expect(lowest(rear)).toBeCloseTo(0.12, 9);
});

test("the diffuser rises at its angle behind the floor", async () => {
  const { part } = await build((car) => (car.aero.diffuser_angle_deg = 20));

  const diffuser = part("diffuser");
  expect(pitchDeg(diffuser)).toBeCloseTo(20, 6);
});

test("the car is the same on both sides and stands on the ground", async () => {
  const { geometry } = await build();

  const all = geometry.parts.flatMap((p: any) => points(p));
  const y = all.map((p: number[]) => p[1]);
  expect(Math.max(...y)).toBeCloseTo(-Math.min(...y), 9);
  expect(Math.min(...all.map((p: number[]) => p[2]))).toBeGreaterThanOrEqual(-1e-9);
  expect(geometry.dimensions.width_m).toBeCloseTo(Math.max(...y) - Math.min(...y), 9);
  const x = all.map((p: number[]) => p[0]);
  expect(geometry.dimensions.length_m).toBeCloseTo(Math.max(...x) - Math.min(...x), 9);
});

test("the body can be painted: it has texture coordinates", async () => {
  const { part } = await build();

  const body = part("body");
  expect(body.material).toBe("body");
  expect(body.uvs.every((v: number) => v >= 0 && v <= 1)).toBe(true);
});

test.each([
  ["number-nose", [0, 0, 1]],
  ["number-left", [0, 1, 0]],
  ["number-right", [0, -1, 0]],
] as const)("the %s plate reads the right way round from outside", async (name, outward) => {
  const { part } = await build();

  const plate = part(name);
  expect(plate.material).toBe("number");
  const corners = points(plate);
  const uv = (u: number, v: number) => {
    const i = [0, 1, 2, 3].find((k) => plate.uvs[2 * k] === u && plate.uvs[2 * k + 1] === v)!;
    expect(i).toBeDefined();
    return corners[i];
  };
  const du = uv(1, 0).map((value, i) => value - uv(0, 0)[i]);
  const dv = uv(0, 1).map((value, i) => value - uv(0, 0)[i]);
  const normal = [
    du[1] * dv[2] - du[2] * dv[1],
    du[2] * dv[0] - du[0] * dv[2],
    du[0] * dv[1] - du[1] * dv[0],
  ];
  const along = normal.reduce((sum, value, i) => sum + value * outward[i], 0);
  expect(along / Math.hypot(...normal)).toBeGreaterThan(0.9);
});
