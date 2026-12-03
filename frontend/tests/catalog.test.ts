// The six module panels are built from the parts catalog.
import { expect, test } from "vitest";

import { exampleCar, load, MINI_PARTS } from "./designer_helpers";

const catalog = () => load("../src/designer/catalog");

function field(modules: any[], path: string): any {
  return modules.flatMap((m) => m.fields).find((f: any) => f.path === path);
}

function paths(modules: any[], id: string): string[] {
  return modules.find((m) => m.id === id).fields.map((f: any) => f.path);
}

test("there are six modules in a fixed order, even with no parts", async () => {
  const { buildModules } = await catalog();

  const modules = buildModules([]);

  expect(modules.map((m: any) => [m.id, m.title])).toEqual([
    ["power_unit", "動力單元"],
    ["aero", "空力套件"],
    ["chassis", "底盤與懸吊"],
    ["tires_brakes", "輪胎與煞車"],
    ["cooling_weight", "冷卻與重量"],
    ["livery", "外觀塗裝"],
  ]);
  expect(modules.flatMap((m: any) => m.fields)).toEqual([]);
});

test("every part lands in its module", async () => {
  const { buildModules } = await catalog();

  const modules = buildModules(MINI_PARTS);

  expect(paths(modules, "tires_brakes").sort()).toEqual(["brakes.material", "tires.compound"]);
  expect(paths(modules, "cooling_weight").sort()).toEqual([
    "cooling.radiator_area_m2",
    "weight.ballast_mass_kg",
  ]);
  expect(paths(modules, "aero")).toEqual(["aero.front_wing.angle_deg"]);
});

test("a part the frontend has never heard of still gets a control", async () => {
  const { buildModules } = await catalog();

  const modules = buildModules([
    { key: "aero.new_flap.angle_deg", min_value: 0, max_value: 5, cost: 1 },
  ]);

  expect(field(modules, "aero.new_flap.angle_deg")).toMatchObject({ kind: "range" });
});

test("a row with limits is a range", async () => {
  const { buildModules } = await catalog();

  expect(field(buildModules(MINI_PARTS), "power_unit.boost_ratio")).toMatchObject({
    kind: "range",
    min: 1,
    max: 4,
    cost: 150,
  });
});

test("rows of the form path=value are the options of one field", async () => {
  const { buildModules } = await catalog();

  expect(field(buildModules(MINI_PARTS), "tires.compound")).toMatchObject({
    kind: "options",
    options: [
      { value: "medium", cost: 40 },
      { value: "soft", cost: 70 },
    ],
  });
});

test("numeric options are in numeric order", async () => {
  const { buildModules } = await catalog();

  const cylinders = field(buildModules(MINI_PARTS), "power_unit.cylinders");

  expect(cylinders.options.map((o: any) => o.value)).toEqual(["6", "8", "10"]);
});

test("a row without limits or value is a free field", async () => {
  const { buildModules } = await catalog();

  expect(field(buildModules(MINI_PARTS), "livery.primary_color")).toMatchObject({
    kind: "free",
  });
});

test("reads a nested value", async () => {
  const { readValue } = await catalog();

  expect(readValue(await exampleCar(), "aero.front_wing.angle_deg")).toBe(12);
});

test.each([
  ["power_unit.cylinders", "8", 8],
  ["aero.front_wing.angle_deg", "14.5", 14.5],
  ["tires.compound", "soft", "soft"],
  ["livery.primary_color", "#00ff00", "#00ff00"],
])("a change of %s keeps the type of the field", async (path, raw, expected) => {
  const { changeValue, readValue } = await catalog();
  const car = await exampleCar();

  const changed = changeValue(car, path, raw, car);

  expect(readValue(changed, path)).toBe(expected);
});

test("a change returns a new car and leaves the old one alone", async () => {
  const { changeValue } = await catalog();
  const car = await exampleCar();

  const changed = changeValue(car, "aero.front_wing.angle_deg", "20", car);

  expect(changed).not.toBe(car);
  expect(car).toEqual(await exampleCar());
});

test("naturally aspirated sets the boost to 1, turbo restores one (C1)", async () => {
  const { changeValue } = await catalog();
  const base = await exampleCar();

  const na = changeValue(base, "power_unit.aspiration", "na", base);
  const turbo = changeValue(na, "power_unit.aspiration", "turbo", base);

  expect(na.power_unit.boost_ratio).toBe(1);
  expect(turbo.power_unit.boost_ratio).toBe(base.power_unit.boost_ratio);
});

test("turbo keeps a boost that is already set (C1)", async () => {
  const { changeValue } = await catalog();
  const base = await exampleCar();
  const car = changeValue(base, "power_unit.boost_ratio", "2.2", base);

  const turbo = changeValue(car, "power_unit.aspiration", "turbo", base);

  expect(turbo.power_unit.boost_ratio).toBe(2.2);
});

test("no ERS storage means no ERS power, and new storage restores it (C3)", async () => {
  const { changeValue } = await catalog();
  const base = await exampleCar();

  const without = changeValue(base, "power_unit.ers_capacity_J", "0", base);
  const again = changeValue(without, "power_unit.ers_capacity_J", "1000000", base);

  expect(without.power_unit.ers_power_W).toBe(0);
  expect(again.power_unit.ers_power_W).toBe(base.power_unit.ers_power_W);
});

test("resizing the ERS storage keeps the power (C3)", async () => {
  const { changeValue } = await catalog();
  const base = await exampleCar();
  const car = changeValue(base, "power_unit.ers_power_W", "50000", base);

  const changed = changeValue(car, "power_unit.ers_capacity_J", "2000000", base);

  expect(changed.power_unit.ers_power_W).toBe(50000);
});
