// Saved laps (docs/decisions/0012 5).
import { expect, test } from "vitest";

import { exampleCar, load } from "./designer_helpers";
import { squareLap } from "./playback_helpers";

const KEY = "racebuilder.runs";

function memory(initial?: string) {
  const values = new Map<string, string>(initial === undefined ? [] : [[KEY, initial]]);
  return {
    values,
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => void values.set(key, value),
    removeItem: (key: string) => void values.delete(key),
  };
}

async function records(storage = memory()) {
  const { createRecords } = await load("../src/playback/records");
  return { store: createRecords({ storage, now: () => "2026-12-08T10:00:00Z" }), storage };
}

const lap = (seconds = 4, extra: object = {}) =>
  squareLap({ t_s: [0, 1, 2, 3, seconds] }, extra);

test("a saved lap keeps the design and the numbers, not the samples", async () => {
  const { store, storage } = await records();
  const car = await exampleCar();

  store.add(lap(4.5), car);

  const [record] = store.getState().records;
  expect(record).toMatchObject({
    name: "紀錄 1",
    saved_at: "2026-12-08T10:00:00Z",
    track_slug: "composite",
    lap_time_s: 4.5,
    spec: car,
    ghost: false,
  });
  expect(record.model_version).toMatch(/^sim-/);
  expect(record).not.toHaveProperty("samples");
  expect(storage.values.get(KEY)).not.toContain("tire_temp_front_C");
});

test("records survive a reload", async () => {
  const { store, storage } = await records();
  store.add(lap(), await exampleCar());

  const { store: again } = await records(storage);

  expect(again.getState().records).toEqual(store.getState().records);
});

test.each(["not json", "{}", '[{"name":1}]'])("unreadable storage %s gives an empty list", async (text) => {
  const { store } = await records(memory(text));

  expect(store.getState().records).toEqual([]);
});

test("records can be renamed and removed, and numbers are not reused", async () => {
  const { store } = await records();
  const car = await exampleCar();
  store.add(lap(), car);
  store.add(lap(), car);
  const [first, second] = store.getState().records;

  store.rename(first.id, "軟胎");
  store.remove(second.id);
  store.add(lap(), car);

  expect(store.getState().records.map((r: any) => r.name)).toEqual(["軟胎", "紀錄 3"]);
});

test("at most three records are ghosts", async () => {
  const { store } = await records();
  const car = await exampleCar();
  for (let i = 0; i < 4; i++) store.add(lap(), car);
  const ids = store.getState().records.map((r: any) => r.id);

  for (const id of ids) store.toggleGhost(id);
  expect(store.getState().records.map((r: any) => r.ghost)).toEqual([true, true, true, false]);

  store.toggleGhost(ids[0]);
  store.toggleGhost(ids[3]);
  expect(store.getState().records.map((r: any) => r.ghost)).toEqual([false, true, true, true]);
});

test("ghosts are counted per track", async () => {
  const { store } = await records();
  const car = await exampleCar();
  for (let i = 0; i < 3; i++) store.add(lap(), car);
  store.add(lap(4, { track_slug: "twisty" }), car);

  for (const record of store.getState().records) store.toggleGhost(record.id);

  expect(store.getState().records.every((r: any) => r.ghost)).toBe(true);
});

test("a full list refuses another record", async () => {
  const { store } = await records();
  const car = await exampleCar();
  for (let i = 0; i < 31; i++) store.add(lap(), car);

  expect(store.getState().records).toHaveLength(30);
  expect(store.getState().error).toContain("30");
});

test("storage that cannot be written is reported", async () => {
  const storage = memory();
  storage.setItem = () => {
    throw new Error("quota");
  };
  const { store } = await records(storage);

  store.add(lap(), await exampleCar());

  expect(store.getState().error).toContain("儲存");
});

test("the differences between two designs are listed in readable units", async () => {
  const { specDiff } = await load("../src/playback/diff");
  const car = await exampleCar();
  const other = structuredClone(car);
  other.tires.compound = "soft";
  other.power_unit.displacement_m3 = 0.002;
  other.livery.number = 99;

  expect(specDiff(car, other)).toEqual([
    { path: "power_unit.displacement_m3", label: "排氣量", from: "1.6 L", to: "2 L" },
    { path: "tires.compound", label: "輪胎配方", from: "中性胎", to: "軟胎" },
  ]);
  expect(specDiff(car, car)).toEqual([]);
});
