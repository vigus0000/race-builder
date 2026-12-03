// A refused save must not leave a trail of empty cars: a car with versions
// cannot be deleted, and neither can an empty one.
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { estimate, exampleCar, load, MINI_PARTS, TRACKS } from "./designer_helpers";

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

async function setup() {
  const { createStore } = await load("../src/designer/store");
  const { ApiFailure } = await load("../src/api/client");
  const car = await exampleCar();
  let cars = 0;
  const api = {
    parts: vi.fn(async () => MINI_PARTS),
    design: vi.fn(async () => ({ budget_limit: 1000, default_car: car })),
    tracks: vi.fn(async () => TRACKS),
    listCars: vi.fn(async () => []),
    createCar: vi.fn(async (_player: number, name: string) => ({ id: ++cars, name })),
    saveVersion: vi.fn(async (_player: number, carId: number, spec: any) => ({
      id: 100,
      car_id: carId,
      version: 1,
      spec_hash: "h",
      spec,
    })),
    estimate: vi.fn(async () => estimate()),
  };
  const storage = { getItem: () => "7", setItem: () => {}, removeItem: () => {} };
  const store = createStore({ api, storage, delayMs: 250 });
  await store.init();
  await vi.advanceTimersByTimeAsync(250);
  const refused = new ApiFailure(422, "validation_error", "拒絕", []);
  return { store, api, refused };
}

test("a design the server calls invalid cannot be saved", async () => {
  const { store, api, refused } = await setup();
  api.estimate.mockRejectedValueOnce(refused);

  store.setValue("chassis.wheelbase_m", "2");
  await vi.advanceTimersByTimeAsync(250);
  expect(store.getState().canSave).toBe(false);

  store.setValue("chassis.wheelbase_m", "3.5");
  await vi.advanceTimersByTimeAsync(250);
  expect(store.getState().canSave).toBe(true);
});

test("a server fault during the estimate does not block saving", async () => {
  const { store, api } = await setup();
  const { ApiFailure } = await load("../src/api/client");
  api.estimate.mockRejectedValueOnce(new ApiFailure(500, "internal_error", "壞了", []));

  store.setValue("chassis.wheelbase_m", "3.5");
  await vi.advanceTimersByTimeAsync(250);

  expect(store.getState().canSave).toBe(true);
});

test("trying again under the same name reuses the empty car", async () => {
  const { store, api, refused } = await setup();
  api.saveVersion.mockRejectedValueOnce(refused);

  await store.saveAsNew("我的車");
  await store.saveAsNew("我的車");

  expect(api.createCar).toHaveBeenCalledTimes(1);
  expect(api.saveVersion.mock.calls.map((c) => c[1])).toEqual([1, 1]);
  expect(store.getState()).toMatchObject({ carId: 1, baseVersionId: 100 });
});

test("a new name, or a car that was saved, makes another car", async () => {
  const { store, api, refused } = await setup();
  api.saveVersion.mockRejectedValueOnce(refused);

  await store.saveAsNew("第一台");
  await store.saveAsNew("第二台");
  await store.saveAsNew("第二台");

  expect(api.createCar).toHaveBeenCalledTimes(3);
});

test("a save in progress cannot be started twice", async () => {
  const { store, api } = await setup();

  await Promise.all([store.saveAsNew("我的車"), store.saveAsNew("我的車")]);

  expect(api.createCar).toHaveBeenCalledTimes(1);
});
