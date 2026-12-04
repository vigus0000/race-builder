// Charts against distance as drawing commands, and where two laps differ most.
import { expect, test } from "vitest";

import { load } from "./designer_helpers";
import { makeLap } from "./playback_helpers";

const chartModule = () => load("../src/playback/chart");
const compareModule = () => load("../src/playback/compare");
const themeModule = () => load("../src/playback/theme");

const SERIES = [
  { label: "本車", color: "#111111", s_m: [0, 500, 1000], values: [20, 80, 50] },
  { label: "幽靈車", color: "#222222", s_m: [0, 500, 1000], values: [30, 80, 40] },
];

async function chart(input: Record<string, unknown> = {}) {
  const { chartLayout, chartScene } = await chartModule();
  const { THEMES } = await themeModule();
  const full = {
    series: SERIES,
    width: 600,
    height: 200,
    length_m: 1000,
    theme: THEMES.light,
    ...input,
  };
  const layout = chartLayout(full);
  const commands: any[] = chartScene(full);
  const of = (role: string) => commands.filter((c) => c.role === role);
  return { layout, commands, of, theme: THEMES.light };
}

test("distance runs left to right across the plot", async () => {
  const { layout } = await chart();

  expect(layout.left).toBeGreaterThan(0);
  expect(layout.right).toBeLessThanOrEqual(600);
  expect(layout.x(0)).toBeCloseTo(layout.left, 9);
  expect(layout.x(1000)).toBeCloseTo(layout.right, 9);
  expect(layout.x(250)).toBeCloseTo((3 * layout.left + layout.right) / 4, 9);
});

test("one value axis holds both cars, with room for every value", async () => {
  const { layout } = await chart();

  expect(layout.bottom).toBeLessThan(200);
  for (const value of [20, 30, 40, 50, 80]) {
    expect(layout.y(value)).toBeGreaterThanOrEqual(layout.top);
    expect(layout.y(value)).toBeLessThanOrEqual(layout.bottom);
  }
  expect(layout.y(80)).toBeLessThan(layout.y(20));
});

test("the value axis is labelled with round numbers that cover the data", async () => {
  const { layout } = await chart();

  const ticks: number[] = layout.yTicks;
  expect(ticks.length).toBeGreaterThanOrEqual(2);
  expect(ticks[0]).toBeLessThanOrEqual(20);
  expect(ticks[ticks.length - 1]).toBeGreaterThanOrEqual(80);
  expect(ticks.every((t) => t % 10 === 0)).toBe(true);
});

test("each car is a two pixel line in its own color", async () => {
  const { layout, of } = await chart();

  const lines = of("series");
  expect(lines.map((c) => [c.kind, c.stroke, c.width])).toEqual([
    ["path", "#111111", 2],
    ["path", "#222222", 2],
  ]);
  expect(lines[0].points).toEqual([
    [layout.x(0), layout.y(20)],
    [layout.x(500), layout.y(80)],
    [layout.x(1000), layout.y(50)],
  ]);
});

test("gears are drawn as steps", async () => {
  const gears = [{ label: "本車", color: "#111111", s_m: [0, 500, 1000], values: [2, 5, 3] }];

  const { layout, of } = await chart({ series: gears, step: true });

  expect(of("series")[0].points).toEqual([
    [layout.x(0), layout.y(2)],
    [layout.x(500), layout.y(2)],
    [layout.x(500), layout.y(5)],
    [layout.x(1000), layout.y(5)],
    [layout.x(1000), layout.y(3)],
  ]);
  expect(layout.yTicks.every((t: number) => Number.isInteger(t))).toBe(true);
});

test("a flat series still gets an axis", async () => {
  const flat = [{ label: "本車", color: "#111111", s_m: [0, 1000], values: [4, 4] }];

  const { layout } = await chart({ series: flat });

  expect(layout.yTicks.length).toBeGreaterThanOrEqual(2);
  expect(Number.isFinite(layout.y(4))).toBe(true);
});

test("grid lines are hairlines and the numbers are text", async () => {
  const { layout, of, theme } = await chart();

  expect(of("grid").length).toBe(layout.yTicks.length);
  expect(of("grid").every((c) => c.width === 1 && c.stroke === theme.grid)).toBe(true);
  const texts = of("tick").map((c) => c.text);
  expect(texts).toContain(String(layout.yTicks[0]));
  expect(texts).toContain("0 m");
  expect(of("tick").every((c) => c.kind === "text")).toBe(true);
});

test("the stretch that differs is shaded behind the lines", async () => {
  const { layout, commands, of } = await chart({
    highlight: { start_s_m: 400, end_s_m: 600 },
  });

  const [shade] = of("highlight");
  expect(shade).toMatchObject({ kind: "rect", x: layout.x(400), y: layout.top });
  expect(shade.w).toBeCloseTo(layout.x(600) - layout.x(400), 9);
  expect(shade.h).toBeCloseTo(layout.bottom - layout.top, 9);
  expect(commands.indexOf(shade)).toBeLessThan(commands.indexOf(of("series")[0]));
});

test("nothing is shaded when nothing differs", async () => {
  const { of } = await chart({ highlight: null });

  expect(of("highlight")).toEqual([]);
});

test("a cursor stands where each car is", async () => {
  const { layout, of } = await chart({
    cursors: [
      { s_m: 250, color: "#111111" },
      { s_m: 750, color: "#222222" },
    ],
  });

  expect(of("cursor").map((c) => [c.stroke, c.points])).toEqual([
    ["#111111", [[layout.x(250), layout.top], [layout.x(250), layout.bottom]]],
    ["#222222", [[layout.x(750), layout.top], [layout.x(750), layout.bottom]]],
  ]);
});

test("a pointer position is turned back into a distance", async () => {
  const { layout } = await chart();

  expect(layout.distanceAt(layout.x(250))).toBeCloseTo(250, 9);
  expect(layout.distanceAt(-100)).toBe(0);
  expect(layout.distanceAt(10_000)).toBe(1000);
});

test("a value at a distance is interpolated, or held for steps", async () => {
  const { valueAt } = await chartModule();

  expect(valueAt(SERIES[0], 250, false)).toBe(50);
  expect(valueAt(SERIES[0], 250, true)).toBe(20);
  expect(valueAt(SERIES[0], 500, true)).toBe(80);
  expect(valueAt(SERIES[0], 2000, false)).toBe(50);
});

/** A lap of 1000 m sampled every `step`, at 50 m/s except in [400, 600). */
function lapAt(middle_mps: number, step = 20) {
  const s: number[] = [];
  const t: number[] = [0];
  for (let at = 0; at <= 1000; at += step) s.push(at);
  for (let i = 1; i < s.length; i++) {
    const v = s[i - 1] >= 400 && s[i - 1] < 600 ? middle_mps : 50;
    t.push(t[i - 1] + (s[i] - s[i - 1]) / v);
  }
  return makeLap({ s_m: s, t_s: t });
}

test("the time at a distance is interpolated", async () => {
  const { timeAt } = await compareModule();

  expect(timeAt(lapAt(50).samples, 500)).toBeCloseTo(10, 9);
  expect(timeAt(lapAt(50).samples, 510)).toBeCloseTo(10.2, 9);
});

test("the stretch with the largest time difference is found", async () => {
  const { largestDifference } = await compareModule();

  const found = largestDifference(lapAt(50), lapAt(25));

  expect(found.start_s_m).toBeCloseTo(400, 6);
  expect(found.end_s_m).toBeCloseTo(600, 6);
  // The car takes 4 s there and the ghost 8 s.
  expect(found.time_s).toBeCloseTo(-4, 9);
});

test("the time is positive where the car is the slower one", async () => {
  const { largestDifference } = await compareModule();

  expect(largestDifference(lapAt(25), lapAt(50)).time_s).toBeCloseTo(4, 9);
});

test("the two laps may be sampled differently", async () => {
  const { largestDifference } = await compareModule();

  const found = largestDifference(lapAt(50, 20), lapAt(25, 8));

  expect(found.start_s_m).toBeCloseTo(400, 6);
  expect(found.time_s).toBeCloseTo(-4, 9);
});

test("equal laps have no stretch that differs", async () => {
  const { largestDifference } = await compareModule();

  expect(largestDifference(lapAt(50), lapAt(50))).toBeNull();
});

test("a lap shorter than the window is one stretch", async () => {
  const { largestDifference } = await compareModule();

  const found = largestDifference(lapAt(50), lapAt(25), 5000);

  expect(found).toMatchObject({ start_s_m: 0, end_s_m: 1000 });
  expect(found.time_s).toBeCloseTo(-4, 9);
});
