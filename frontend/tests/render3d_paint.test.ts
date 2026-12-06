// The livery as painting commands on a unit square, and the editor's inputs.
// On the body texture x runs from the tail to the nose and y = 0.5 is the top.
import { expect, test } from "vitest";

import { load } from "./designer_helpers";

const paintModule = () => load("../src/render3d/paint");
const liveryModule = () => load("../src/render3d/livery");

const LIVERY = { primary_color: "#d4202a", secondary_color: "#111111", pattern: "solid", number: 7 };

/** The color on top at a point of the square. */
function colorAt(commands: any[], x: number, y: number): string | undefined {
  return commands
    .filter((c) => c.kind === "rect" && x >= c.x && x < c.x + c.w && y >= c.y && y < c.y + c.h)
    .pop()?.fill;
}

async function body(changes: object = {}) {
  const { bodyPaint } = await paintModule();
  return bodyPaint({ ...LIVERY, ...changes }) as any[];
}

test("solid is the primary color everywhere", async () => {
  const commands = await body();

  for (const [x, y] of [[0, 0], [0.5, 0.5], [0.99, 0.99]]) {
    expect(colorAt(commands, x, y)).toBe("#d4202a");
  }
});

test("a stripe runs along the top", async () => {
  const commands = await body({ pattern: "stripe" });

  expect(colorAt(commands, 0.05, 0.5)).toBe("#111111");
  expect(colorAt(commands, 0.95, 0.5)).toBe("#111111");
  expect(colorAt(commands, 0.5, 0.1)).toBe("#d4202a");
  expect(colorAt(commands, 0.5, 0.9)).toBe("#d4202a");
});

test("checker alternates the two colors in both directions", async () => {
  const { CHECKS } = await paintModule();
  const commands = await body({ pattern: "checker" });
  const middle = (i: number) => (i + 0.5) / CHECKS;

  const here = colorAt(commands, middle(0), middle(0));
  expect(colorAt(commands, middle(1), middle(0))).not.toBe(here);
  expect(colorAt(commands, middle(0), middle(1))).not.toBe(here);
  expect(colorAt(commands, middle(1), middle(1))).toBe(here);
});

test("a gradient runs from the secondary at the tail to the primary at the nose", async () => {
  const commands = await body({ pattern: "gradient", primary_color: "#ffffff", secondary_color: "#000000" });
  const grey = (x: number) => parseInt(colorAt(commands, x, 0.5)!.slice(1, 3), 16);

  expect(grey(0)).toBe(0);
  expect(grey(0.9999)).toBe(255);
  expect(grey(0.25)).toBeLessThan(grey(0.5));
  expect(grey(0.5)).toBeLessThan(grey(0.75));
});

test("painting stays on the square", async () => {
  for (const pattern of ["solid", "stripe", "checker", "gradient"]) {
    for (const c of await body({ pattern })) {
      expect(c.x).toBeGreaterThanOrEqual(0);
      expect(c.y).toBeGreaterThanOrEqual(0);
      expect(c.x + c.w).toBeLessThanOrEqual(1 + 1e-9);
      expect(c.y + c.h).toBeLessThanOrEqual(1 + 1e-9);
    }
  }
});

test.each([
  ["#ffffff", "#000000"],
  ["#111111", "#ffffff"],
  ["#ffd000", "#000000"],
  ["#1030a0", "#ffffff"],
])("on a %s plate the number is written in %s", async (plate, ink) => {
  const { numberPaint } = await paintModule();

  const commands = numberPaint({ ...LIVERY, secondary_color: plate, number: 42 }) as any[];

  expect(colorAt(commands, 0.5, 0.5)).toBe(plate);
  expect(commands.filter((c) => c.kind === "text")).toEqual([
    expect.objectContaining({ text: "42", fill: ink, x: 0.5, y: 0.5 }),
  ]);
});

test.each([
  ["#00FF00", "#00ff00"],
  ["00ff00", "#00ff00"],
  [" #AbCdEf ", "#abcdef"],
])("the color code %j is read as %s", async (raw, color) => {
  const { readColor } = await liveryModule();

  expect(readColor(raw)).toBe(color);
});

test.each(["", "#12345", "#1234567", "#gggggg", "red", "#fff"])(
  "%j is not a color code",
  async (raw) => {
    const { readColor } = await liveryModule();

    expect(readColor(raw)).toBeNull();
  },
);

test.each([
  ["0", 0],
  ["7", 7],
  [" 99 ", 99],
])("%j is a car number", async (raw, number) => {
  const { readNumber } = await liveryModule();

  expect(readNumber(raw)).toBe(number);
});

test.each(["", "-1", "100", "1.5", "7a", "1e1"])("%j is not a car number", async (raw) => {
  const { readNumber } = await liveryModule();

  expect(readNumber(raw)).toBeNull();
});
