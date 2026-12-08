// Settings are shown in units that read well; the design keeps SI.
import { expect, test } from "vitest";

import { load } from "./designer_helpers";

const units = () => load("../src/designer/units");

test.each([
  ["power_unit.displacement_m3", 0.0016, "1.6", "L"],
  ["power_unit.ers_capacity_J", 4_000_000, "4", "MJ"],
  ["power_unit.ers_power_W", 120_000, "120", "kW"],
  ["aero.ride_height_front_m", 0.03, "30", "mm"],
  ["tires.width_m", 0.355, "355", "mm"],
  ["chassis.spring_rate_front_Npm", 200_000, "200", "kN/m"],
  ["brakes.bias_front", 0.58, "58", "%"],
  ["weight.ballast_x_frac", 0.5, "50", "%"],
  ["aero.rear_wing.angle_deg", 15, "15", "°"],
  ["power_unit.max_rpm", 15000, "15000", "rpm"],
])("%s: %s is shown as %s %s and read back", async (path, stored, shown, unit) => {
  const { shownValue, storedValue, shownUnit } = await units();

  expect(shownValue(path, stored)).toBe(shown);
  expect(shownUnit(path)).toBe(unit);
  expect(storedValue(path, shown)).toBe(String(stored));
});

test("an emptied or unreadable box stays unreadable", async () => {
  const { storedValue } = await units();

  expect(storedValue("power_unit.displacement_m3", "")).toBe("");
  expect(storedValue("power_unit.displacement_m3", "abc")).toBe("abc");
});

test("a value with a unit reads as one phrase", async () => {
  const { describeValue } = await units();

  expect(describeValue("power_unit.displacement_m3", 0.0016)).toBe("1.6 L");
  expect(describeValue("tires.compound", "soft")).toBe("軟胎");
  expect(describeValue("power_unit.cylinders", 8)).toBe("8 個");
});
