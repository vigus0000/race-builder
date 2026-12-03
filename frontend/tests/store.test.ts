// The designer's state and actions, without any DOM.
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { estimate, exampleCar, EXAMPLE_COST, load, MINI_PARTS, TRACKS } from "./designer_helpers";

const PLAYER_KEY = "racebuilder.player_id";

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

const wait = (ms = 250) => vi.advanceTimersByTimeAsync(ms);

function memoryStorage(initial: Record<string, string> = {}) {
  const data = new Map(Object.entries(initial));
  return {
    getItem: (key: string) => data.get(key) ?? null,
    setItem: (key: string, value: string) => void data.set(key, value),
    removeItem: (key: string) => void data.delete(key),
  };
}

async function setup({ playerId, limit = 1000 }: { playerId?: number; limit?: number } = {}) {
  const { createStore } = await load("../src/designer/store");
  const { ApiFailure } = await load("../src/api/client");
  const car = await exampleCar();
  let versions = 0;
  const api = {
    parts: vi.fn(async () => MINI_PARTS),
    design: vi.fn(async () => ({ budget_limit: limit, default_car: car })),
    tracks: vi.fn(async () => TRACKS),
    createPlayer: vi.fn(async (name: string) => ({ id: 7, name })),
    listCars: vi.fn(async (_player: number) => [{ id: 3, name: "舊車" }]),
    createCar: vi.fn(async (_player: number, name: string) => ({ id: 4, name })),
    listVersions: vi.fn(async (_player: number, _car: number): Promise<any[]> => []),
    saveVersion: vi.fn(async (_player: number, carId: number, spec: any) => {
      versions += 1;
      return { id: 100 + versions, car_id: carId, version: versions, spec_hash: "h", spec };
    }),
    estimate: vi.fn(async (_player: number | null, _request: any) => estimate()),
  };
  const storage = memoryStorage(playerId ? { [PLAYER_KEY]: String(playerId) } : {});
  const store = createStore({ api, storage, delayMs: 250 });
  const refuse = (status: number, details: any[] = []) =>
    new ApiFailure(status, "refused", "伺服器拒絕", details);
  return { store, api, storage, car, refuse };
}

async function ready(options: Parameters<typeof setup>[0] = {}) {
  const context = await setup(options);
  await context.store.init();
  await wait();
  context.api.estimate.mockClear();
  return context;
}

test("init loads the catalog, the budget and the default car", async () => {
  const { store, car } = await setup();

  await store.init();

  const state = store.getState();
  expect(state.status).toBe("ready");
  expect(state.car).toEqual(car);
  expect(state.modules).toHaveLength(6);
  expect(state.budgetLimit).toBe(1000);
  expect(state.quote.total).toBeCloseTo(EXAMPLE_COST, 9);
  expect(state.playerId).toBeNull();
  expect(state.canSave).toBe(false);
});

test("a failed init is reported", async () => {
  const { store, api, refuse } = await setup();
  api.parts.mockRejectedValue(refuse(500));

  await store.init();

  expect(store.getState().status).toBe("error");
});

test("the first estimate compares the default car with the example car", async () => {
  const { store, api, car } = await setup();

  await store.init();
  await wait(249);
  expect(api.estimate).not.toHaveBeenCalled();
  await wait(1);

  expect(api.estimate).toHaveBeenCalledWith(null, { car, base: null, track_slug: "composite" });
  expect(store.getState().estimate).toEqual(estimate());
});

test("a stored player is used again", async () => {
  const { store, api } = await setup({ playerId: 7 });

  await store.init();

  expect(api.listCars).toHaveBeenCalledWith(7);
  expect(store.getState()).toMatchObject({
    playerId: 7,
    cars: [{ id: 3, name: "舊車" }],
    canSave: true,
  });
});

test("a stored player the server no longer knows is forgotten", async () => {
  const { store, api, storage, refuse } = await setup({ playerId: 7 });
  api.listCars.mockRejectedValue(refuse(400));

  await store.init();

  expect(store.getState()).toMatchObject({ status: "ready", playerId: null });
  expect(storage.getItem(PLAYER_KEY)).toBeNull();
});

test("a new player is remembered", async () => {
  const { store, storage } = await ready();

  await store.createPlayer("alice");

  expect(store.getState()).toMatchObject({ playerId: 7, canSave: true });
  expect(storage.getItem(PLAYER_KEY)).toBe("7");
});

test("a name that is taken is reported and nothing is stored", async () => {
  const { store, api, storage, refuse } = await ready();
  api.createPlayer.mockRejectedValue(refuse(409));

  await store.createPlayer("alice");

  expect(store.getState().playerId).toBeNull();
  expect(store.getState().error.message).toBeTruthy();
  expect(storage.getItem(PLAYER_KEY)).toBeNull();
});

test("a change updates the car and the budget at once", async () => {
  const { store } = await ready();

  store.setValue("tires.compound", "soft");

  expect(store.getState().car.tires.compound).toBe("soft");
  expect(store.getState().quote.total).toBeCloseTo(EXAMPLE_COST + 30, 9);
  expect(store.getState().quote.remaining).toBeCloseTo(1000 - EXAMPLE_COST - 30, 9);
});

test("quick changes ask for one estimate, of the last car", async () => {
  const { store, api } = await ready();

  store.setValue("aero.front_wing.angle_deg", "13");
  await wait(100);
  store.setValue("aero.front_wing.angle_deg", "14");
  await wait(250);

  expect(api.estimate).toHaveBeenCalledTimes(1);
  expect(api.estimate.mock.calls[0][1].car.aero.front_wing.angle_deg).toBe(14);
});

test("changing the track estimates on that track", async () => {
  const { store, api } = await ready();

  store.setTrack("twisty");
  await wait();

  expect(api.estimate.mock.calls[0][1].track_slug).toBe("twisty");
});

test("a failed estimate is reported and cleared by the next good one", async () => {
  const { store, api, refuse } = await ready();
  api.estimate.mockRejectedValueOnce(refuse(422, [{ path: "chassis.wheelbase_m", reason: "r" }]));

  store.setValue("chassis.wheelbase_m", "2");
  await wait();
  expect(store.getState().estimateError.details[0].path).toBe("chassis.wheelbase_m");
  expect(store.getState().estimate).toBeNull();

  store.setValue("chassis.wheelbase_m", "3.5");
  await wait();
  expect(store.getState().estimateError).toBeNull();
  expect(store.getState().estimate).not.toBeNull();
});

test("a car over budget can be neither saved nor estimated", async () => {
  const { store, api } = await ready({ playerId: 7, limit: 100 });

  expect(store.getState().quote.over).toBe(true);
  expect(store.getState().canSave).toBe(false);
  await store.saveAsNew("x");
  store.setValue("tires.compound", "soft");
  await wait();

  expect(api.createCar).not.toHaveBeenCalled();
  expect(api.saveVersion).not.toHaveBeenCalled();
  expect(api.estimate).not.toHaveBeenCalled();
});

test("a value that is not sold cannot be saved", async () => {
  const { store } = await ready({ playerId: 7 });

  store.setValue("power_unit.cylinders", "9");

  expect(store.getState().quote.invalid).toEqual(["power_unit.cylinders"]);
  expect(store.getState().canSave).toBe(false);
});

test("saving a new car creates it and stores the first version", async () => {
  const { store, api } = await ready({ playerId: 7 });
  store.setValue("tires.compound", "soft");

  await store.saveAsNew("我的車");

  expect(api.createCar).toHaveBeenCalledWith(7, "我的車");
  expect(api.saveVersion).toHaveBeenCalledWith(7, 4, store.getState().car);
  expect(store.getState()).toMatchObject({ carId: 4, baseVersionId: 101, error: null });
});

test("the saved version becomes the baseline", async () => {
  const { store, api } = await ready({ playerId: 7 });

  await store.saveAsNew("我的車");
  await wait();

  expect(api.estimate.mock.calls[0]).toEqual([
    7,
    { car: store.getState().car, base: { car_version_id: 101 }, track_slug: "composite" },
  ]);
});

test("saving a new version adds to the current car", async () => {
  const { store, api } = await ready({ playerId: 7 });
  await store.saveAsNew("我的車");

  await store.saveVersion();

  expect(api.createCar).toHaveBeenCalledTimes(1);
  expect(api.saveVersion).toHaveBeenLastCalledWith(7, 4, store.getState().car);
  expect(store.getState().baseVersionId).toBe(102);
});

test("there is no new version without a current car", async () => {
  const { store, api } = await ready({ playerId: 7 });

  await store.saveVersion();

  expect(api.saveVersion).not.toHaveBeenCalled();
});

test("a save the server refuses is reported with its details", async () => {
  const { store, api, refuse } = await ready({ playerId: 7 });
  api.saveVersion.mockRejectedValue(refuse(422, [{ path: "budget", reason: "超過預算" }]));

  await store.saveAsNew("我的車");

  expect(store.getState().error.details).toEqual([{ path: "budget", reason: "超過預算" }]);
  expect(store.getState().baseVersionId).toBeNull();
});

test("loading takes the latest version as the car and the baseline", async () => {
  const { store, api, car } = await ready({ playerId: 7 });
  const newer = structuredClone(car);
  newer.tires.compound = "soft";
  api.listVersions.mockResolvedValue([
    { id: 11, car_id: 3, version: 1, spec_hash: "a", spec: car },
    { id: 12, car_id: 3, version: 2, spec_hash: "b", spec: newer },
  ]);

  await store.load(3);
  await wait();

  expect(api.listVersions).toHaveBeenCalledWith(7, 3);
  expect(store.getState()).toMatchObject({ car: newer, carId: 3, baseVersionId: 12 });
  expect(api.estimate.mock.calls[0][1].base).toEqual({ car_version_id: 12 });
});

test("loading a car with no version keeps the current design", async () => {
  const { store, car } = await ready({ playerId: 7 });

  await store.load(3);

  expect(store.getState().car).toEqual(car);
  expect(store.getState().carId).toBeNull();
  expect(store.getState().error.message).toBeTruthy();
});

test("subscribers hear about changes until they leave", async () => {
  const { store } = await ready();
  const listener = vi.fn();

  const leave = store.subscribe(listener);
  store.setValue("tires.compound", "soft");
  expect(listener).toHaveBeenCalled();

  listener.mockClear();
  leave();
  store.setValue("tires.compound", "medium");
  expect(listener).not.toHaveBeenCalled();
});
