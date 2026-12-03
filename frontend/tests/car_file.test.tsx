// Exporting and importing the current design, and no testing over budget
// (docs/decisions/0008 section 11).
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/preact";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { estimate, exampleCar, load, MINI_PARTS, TRACKS } from "./designer_helpers";

const PLAYER_KEY = "racebuilder.player_id";

beforeEach(() => localStorage.clear());

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  localStorage.clear();
});

function carFile(car: unknown, changes: Record<string, unknown> = {}): string {
  return JSON.stringify({
    format: "racebuilder.car",
    format_version: 1,
    name: "朋友的車",
    car,
    ...changes,
  });
}

async function softCar(): Promise<any> {
  const car = await exampleCar();
  car.tires.compound = "soft";
  return car;
}

/** Costs 512 with MINI_PARTS. */
async function dearCar(): Promise<any> {
  const car = await exampleCar();
  car.cooling.radiator_area_m2 = 1.5;
  return car;
}

// The store

async function setup({ limit = 1000, playerId }: { limit?: number; playerId?: number } = {}) {
  vi.useFakeTimers();
  const { createStore } = await load("../src/designer/store");
  const car = await exampleCar();
  const api = {
    parts: vi.fn(async () => MINI_PARTS),
    design: vi.fn(async () => ({ budget_limit: limit, default_car: car })),
    tracks: vi.fn(async () => TRACKS),
    listCars: vi.fn(async () => [{ id: 3, name: "舊車" }]),
    listVersions: vi.fn(async () => [{ id: 11, car_id: 3, version: 1, spec_hash: "a", spec: car }]),
    createCar: vi.fn(async (_player: number, name: string) => ({ id: 4, name })),
    saveVersion: vi.fn(async (_player: number, carId: number, spec: any) => ({
      id: 100,
      car_id: carId,
      version: 1,
      spec_hash: "h",
      spec,
    })),
    estimate: vi.fn(async (_player: number | null, _request: any) => estimate()),
  };
  const data = new Map(playerId ? [[PLAYER_KEY, String(playerId)]] : []);
  const storage = {
    getItem: (key: string) => data.get(key) ?? null,
    setItem: (key: string, value: string) => void data.set(key, value),
    removeItem: (key: string) => void data.delete(key),
  };
  const store = createStore({ api, storage, delayMs: 250 });
  await store.init();
  const wait = (ms = 250) => vi.advanceTimersByTimeAsync(ms);
  await wait();
  api.estimate.mockClear();
  return { store, api, car, wait };
}

test("an export is the design on screen, saved or not, and needs no player", async () => {
  const { store } = await setup();
  store.setValue("tires.compound", "soft");

  const file = store.exportDesign();

  expect(file.filename).toBe("我的賽車.json");
  expect(JSON.parse(file.text)).toEqual({
    format: "racebuilder.car",
    format_version: 1,
    name: "我的賽車",
    car: store.getState().car,
  });
});

test.each([
  ["a/b:c", "a_b_c.json", "a/b:c"],
  ["  ", "賽車.json", "賽車"],
])("the car name %j gives the file %s", async (typed, filename, name) => {
  const { store } = await setup();

  store.setCarName(typed);
  const file = store.exportDesign();

  expect(file.filename).toBe(filename);
  expect(JSON.parse(file.text).name).toBe(name);
});

test("a car over budget can still be exported", async () => {
  const { store } = await setup({ limit: 100 });

  expect(JSON.parse(store.exportDesign().text).car).toEqual(store.getState().car);
});

test("loading a saved car takes its name", async () => {
  const { store } = await setup({ playerId: 7 });

  await store.load(3);

  expect(store.getState().carName).toBe("舊車");
});

test("an import becomes the design, without a player and without saving", async () => {
  const { store, api, wait } = await setup();
  const imported = await softCar();

  store.importDesign(carFile(imported));
  await wait();

  expect(store.getState()).toMatchObject({
    car: imported,
    carName: "朋友的車",
    carId: null,
    baseVersionId: null,
    error: null,
  });
  expect(api.createCar).not.toHaveBeenCalled();
  expect(api.saveVersion).not.toHaveBeenCalled();
  expect(api.estimate.mock.calls[0][1]).toMatchObject({ car: imported, base: null });
});

test("an imported design is not tied to the car that was open", async () => {
  const { store } = await setup({ playerId: 7 });
  await store.load(3);

  store.importDesign(carFile(await softCar()));

  expect(store.getState()).toMatchObject({ carId: null, baseVersionId: null });
});

test("a car over budget is imported but neither tested nor saved", async () => {
  const { store, api, wait } = await setup({ limit: 500, playerId: 7 });
  const dear = await dearCar();

  store.importDesign(carFile(dear));
  await wait(1000);

  expect(store.getState().car).toEqual(dear);
  expect(store.getState()).toMatchObject({
    error: null,
    estimate: null,
    estimating: false,
    canSave: false,
  });
  expect(store.getState().quote.over).toBe(true);
  expect(api.estimate).not.toHaveBeenCalled();
});

test("an imported value that is not sold is shown but not tested", async () => {
  const { store, api, wait } = await setup();
  const car = await exampleCar();
  car.power_unit.cylinders = 9;

  store.importDesign(carFile(car));
  await wait();

  expect(store.getState().quote.invalid).toEqual(["power_unit.cylinders"]);
  expect(api.estimate).not.toHaveBeenCalled();
});

test("what was exported can be imported again", async () => {
  const first = await setup();
  first.store.setValue("tires.compound", "soft");
  const file = first.store.exportDesign();
  const second = await setup();

  second.store.importDesign(file.text);

  expect(second.store.getState().car).toEqual(first.store.getState().car);
});

test("a file that is not JSON is reported", async () => {
  const { store, car } = await setup();

  store.importDesign("not json {");

  expect(store.getState().error.message).toContain("JSON");
  expect(store.getState().car).toEqual(car);
});

test.each([
  ["another format", (car: any) => carFile(car, { format: "other" })],
  ["a later version", (car: any) => carFile(car, { format_version: 2 })],
  ["no car", () => carFile(undefined)],
  ["a missing field", (car: any) => (delete car.tires.compound, carFile(car))],
  ["an unknown field", (car: any) => ((car.tires.spare = 1), carFile(car))],
  ["a wrong type", (car: any) => ((car.aero.front_wing.angle_deg = "12"), carFile(car))],
  ["a block that is not an object", (car: any) => ((car.aero = null), carFile(car))],
  ["not an object", () => "42"],
])("a file with %s is not a car and changes nothing", async (_label, make) => {
  const { store, car } = await setup();

  store.importDesign(make(await exampleCar()));

  expect(store.getState().error.message).toContain("車輛設定檔");
  expect(store.getState().car).toEqual(car);
});

test("going over budget stops the test and coming back resumes it", async () => {
  const { store, api, wait } = await setup({ limit: 500 });

  store.setValue("cooling.radiator_area_m2", "1.5");
  await wait(1000);
  expect(store.getState().estimate).toBeNull();
  expect(api.estimate).not.toHaveBeenCalled();

  store.setValue("cooling.radiator_area_m2", "0.4");
  await wait();
  expect(api.estimate).toHaveBeenCalledTimes(1);
  expect(store.getState().estimate).not.toBeNull();
});

test("a request still waiting is dropped when the car goes over budget", async () => {
  const { store, api, wait } = await setup({ limit: 500 });

  store.setValue("tires.compound", "soft");
  await wait(100);
  store.setValue("cooling.radiator_area_m2", "1.5");
  await wait(1000);

  expect(api.estimate).not.toHaveBeenCalled();
});

test("an answer arriving after the car went over budget is dropped", async () => {
  const { store, api, wait } = await setup({ limit: 500 });
  let answer!: (value: any) => void;
  api.estimate.mockImplementationOnce(() => new Promise((resolve) => (answer = resolve)));
  store.setValue("tires.compound", "soft");
  await wait();

  store.setValue("cooling.radiator_area_m2", "1.5");
  answer(estimate());
  await wait(0);

  expect(store.getState().estimate).toBeNull();
});

// The screen

async function open() {
  const car = await exampleCar();
  const requests: string[] = [];
  const routes: Record<string, unknown> = {
    "GET /api/health": { status: "ok" },
    "GET /api/parts": MINI_PARTS,
    "GET /api/design": { budget_limit: 500, default_car: car },
    "GET /api/tracks": TRACKS,
    "POST /api/estimate": estimate(),
    "GET /api/cars": [{ id: 3, name: "舊車" }],
  };
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    const request = `${init?.method ?? "GET"} ${url}`;
    requests.push(request);
    const body = routes[request];
    return new Response(JSON.stringify(body ?? null), { status: body ? 200 : 404 });
  });
  const { App } = await load("../src/App");
  const view = render(<App />);
  await screen.findByRole("heading", { level: 2, name: "動力單元" });
  const control = <T extends Element = HTMLInputElement>(path: string, tag: string) =>
    view.container.querySelector<T>(`[data-path="${path}"] ${tag}`)!;
  const rows = () => view.container.querySelectorAll("[data-metric]").length;
  return { ...view, requests, control, rows };
}

const fileInput = () => screen.getByLabelText("匯入 JSON") as HTMLInputElement;

function choose(text: string) {
  const file = new File([text], "car.json", { type: "application/json" });
  fireEvent.change(fileInput(), { target: { files: [file] } });
}

test("the design is exported without a player or a saved car", async () => {
  const blobs: Blob[] = [];
  const downloads: string[] = [];
  const original = { create: URL.createObjectURL, revoke: URL.revokeObjectURL };
  URL.createObjectURL = (blob: any) => (blobs.push(blob), "blob:car");
  URL.revokeObjectURL = () => {};
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (
    this: HTMLAnchorElement,
  ) {
    downloads.push(this.download);
  });
  try {
    await open();

    fireEvent.click(screen.getByRole("button", { name: "匯出目前設定" }));

    expect(downloads).toEqual(["我的賽車.json"]);
    expect(blobs[0].type).toBe("application/json");
  } finally {
    URL.createObjectURL = original.create;
    URL.revokeObjectURL = original.revoke;
  }
});

test("choosing a file puts its design on screen without a player", async () => {
  const { control, requests } = await open();
  expect(fileInput().disabled).toBe(false);

  choose(carFile(await softCar()));

  await waitFor(() =>
    expect(control<HTMLSelectElement>("tires.compound", "select").value).toBe("soft"),
  );
  expect((screen.getByLabelText("車名") as HTMLInputElement).value).toBe("朋友的車");
  expect(requests.filter((r) => r.startsWith("POST /api/cars"))).toEqual([]);
});

test("a car over budget is loaded and the page says it cannot be tested", async () => {
  const { rows } = await open();
  await waitFor(() => expect(rows()).toBeGreaterThan(0));

  choose(carFile(await dearCar()));

  await waitFor(() => expect(screen.getByText(/超出預算，無法測試/)).toBeTruthy());
  expect(screen.getByTestId("budget").getAttribute("data-over")).toBe("true");
  expect(rows()).toBe(0);
});

test("a design pushed over budget by hand is treated the same way", async () => {
  const { control, rows } = await open();
  await waitFor(() => expect(rows()).toBeGreaterThan(0));
  const radiator = () => control("cooling.radiator_area_m2", 'input[type="range"]');

  fireEvent.input(radiator(), { target: { value: "1.5" } });
  await waitFor(() => expect(screen.getByText(/超出預算，無法測試/)).toBeTruthy());
  expect(rows()).toBe(0);

  fireEvent.input(radiator(), { target: { value: "0.4" } });
  await waitFor(() => expect(rows()).toBeGreaterThan(0));
  expect(screen.queryByText(/無法測試/)).toBeNull();
});

test("saved cars no longer have their own export button", async () => {
  localStorage.setItem(PLAYER_KEY, "7");
  await open();

  await screen.findByRole("button", { name: "載入 舊車" });

  expect(screen.queryByRole("button", { name: "匯出 舊車" })).toBeNull();
});
