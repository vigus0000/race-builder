// How the difference from the baseline car is shown (docs/decisions/0008 6.3).
import { expect, test } from "vitest";

import { estimate, load, METRICS } from "./designer_helpers";

const delta = () => load("../src/designer/delta");

async function row(name: string, value: number): Promise<any> {
  const { deltaRows } = await delta();
  return deltaRows(estimate({ [name]: value })).find((r: any) => r.key === name);
}

test("there is one row for every metric", async () => {
  const { deltaRows } = await delta();

  const rows = deltaRows(estimate());

  expect(rows.map((r: any) => r.key)).toEqual(METRICS);
  expect(rows.every((r: any) => r.label.length > 0)).toBe(true);
});

test.each([
  ["lap_time_s", -0.5],
  ["brake_dist_300_0_m", -3],
  ["engine_temp_max_C", -4],
  ["drag_ref_N", -50],
  ["total_mass_kg", -5],
  ["v_max_mps", 2],
  ["ay_max_g", 0.1],
  ["reliability_index", 0.05],
  ["downforce_ref_N", 100],
  ["peak_power_W", 5000],
])("%s changing by %s is better, the opposite is worse", async (name, good) => {
  expect((await row(name, good)).tone).toBe("better");
  expect((await row(name, -good)).tone).toBe("worse");
});

test("tyre temperature is neither better nor worse", async () => {
  expect((await row("tire_temp_max_C", 8)).tone).toBe("neutral");
  expect((await row("tire_temp_max_C", -8)).tone).toBe("neutral");
});

test.each(METRICS)("%s with no change is the same", async (name) => {
  expect((await row(name, 0)).tone).toBe("same");
});

test("a change that rounds to zero is the same", async () => {
  expect((await row("lap_time_s", 1e-9)).tone).toBe("same");
  expect((await row("v_max_mps", -0.001)).tone).toBe("same");
});

test("the shown difference carries its sign", async () => {
  expect((await row("v_max_mps", 2)).text.startsWith("+")).toBe(true);
  expect((await row("v_max_mps", -2)).text.startsWith("-")).toBe(true);
});

test("the main cost is named", async () => {
  const { mainCostLabel } = await delta();

  expect(mainCostLabel(estimate({}, "v_max_mps"))).toBe("最高速");
  expect(mainCostLabel(estimate())).toBeNull();
});
