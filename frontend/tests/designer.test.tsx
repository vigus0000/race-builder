// The designer page: the screen only shows what the store holds.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/preact";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { estimate, exampleCar, load, MINI_PARTS, TRACKS } from "./designer_helpers";

const PLAYER_KEY = "racebuilder.player_id";

let requests: string[] = [];

/** A server good enough for the page, with a budget of 500. */
async function serve() {
  const car = await exampleCar();
  const loaded = structuredClone(car);
  loaded.tires.compound = "soft";
  const routes: Record<string, unknown> = {
    "GET /api/health": { status: "ok" },
    "GET /api/parts": MINI_PARTS,
    "GET /api/design": { budget_limit: 500, default_car: car },
    "GET /api/tracks": TRACKS,
    "POST /api/estimate": estimate({ lap_time_s: -0.5, v_max_mps: -3 }, "v_max_mps"),
    "POST /api/players": { id: 7, name: "alice" },
    "GET /api/cars": [{ id: 3, name: "舊車" }],
    "POST /api/cars": { id: 4, name: "我的賽車" },
    "GET /api/cars/3/versions": [{ id: 11, car_id: 3, version: 1, spec_hash: "a", spec: loaded }],
    "POST /api/cars/4/versions": { id: 12, car_id: 4, version: 1, spec_hash: "b", spec: car },
  };
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    const request = `${init?.method ?? "GET"} ${url}`;
    requests.push(request);
    const body = routes[request];
    return new Response(JSON.stringify(body ?? null), { status: body ? 200 : 404 });
  });
}

beforeEach(() => {
  requests = [];
  localStorage.clear();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  localStorage.clear();
});

async function open() {
  await serve();
  const { App } = await load("../src/App");
  const view = render(<App />);
  await screen.findByRole("heading", { level: 2, name: "動力單元" });
  const find = <T extends Element>(selector: string): T => {
    const element = view.container.querySelector<T>(selector);
    expect(element, selector).not.toBeNull();
    return element!;
  };
  const control = <T extends Element = HTMLInputElement>(path: string, tag: string) =>
    find<T>(`[data-path="${path}"] ${tag}`);
  return { ...view, find, control };
}

const button = (name: string) => screen.getByRole("button", { name }) as HTMLButtonElement;

test("shows the six module panels", async () => {
  await open();

  for (const name of ["動力單元", "空力套件", "底盤與懸吊", "輪胎與煞車", "冷卻與重量", "外觀塗裝"]) {
    expect(screen.getByRole("heading", { level: 2, name })).toBeTruthy();
  }
});

test("builds the controls from the catalog", async () => {
  const { control, container } = await open();

  const compound = control<HTMLSelectElement>("tires.compound", "select");
  expect([...compound.options].map((o) => o.value)).toEqual(["medium", "soft"]);
  expect(compound.value).toBe("medium");
  const boost = control("power_unit.boost_ratio", 'input[type="range"]');
  expect([boost.min, boost.max, boost.value]).toEqual(["1", "4", "3"]);
  expect(control("livery.primary_color", 'input[type="color"]').value).toBe("#d4202a");
  expect(container.querySelector('[data-path="aero.rear_wing.angle_deg"]')).toBeNull();
});

test("shows the remaining budget and follows changes", async () => {
  const { control } = await open();
  expect(screen.getByTestId("budget-remaining").textContent).toContain("48.7");

  fireEvent.change(control("tires.compound", "select"), { target: { value: "soft" } });

  await waitFor(() =>
    expect(screen.getByTestId("budget-remaining").textContent).toContain("18.7"),
  );
});

test("a car over budget cannot be saved", async () => {
  localStorage.setItem(PLAYER_KEY, "7");
  const { control } = await open();
  await waitFor(() => expect(button("存成新車").disabled).toBe(false));

  fireEvent.input(control("cooling.radiator_area_m2", 'input[type="range"]'), {
    target: { value: "1.5" },
  });

  await waitFor(() => expect(button("存成新車").disabled).toBe(true));
  expect(screen.getByTestId("budget").getAttribute("data-over")).toBe("true");
});

test("saves a new car", async () => {
  localStorage.setItem(PLAYER_KEY, "7");
  await open();
  await waitFor(() => expect(button("存成新車").disabled).toBe(false));

  fireEvent.click(button("存成新車"));

  await waitFor(() => expect(requests).toContain("POST /api/cars/4/versions"));
  expect(requests).toContain("POST /api/cars");
});

test("asks for a player name first and remembers the player", async () => {
  await open();
  expect(button("存成新車").disabled).toBe(true);

  fireEvent.input(screen.getByLabelText("玩家名稱"), { target: { value: "alice" } });
  fireEvent.click(button("建立玩家"));

  await waitFor(() => expect(localStorage.getItem(PLAYER_KEY)).toBe("7"));
  await waitFor(() => expect(button("存成新車").disabled).toBe(false));
});

test("loads a saved car", async () => {
  localStorage.setItem(PLAYER_KEY, "7");
  const { control } = await open();

  fireEvent.click(await screen.findByRole("button", { name: "載入 舊車" }));

  await waitFor(() =>
    expect(control<HTMLSelectElement>("tires.compound", "select").value).toBe("soft"),
  );
});

test("shows the difference from the baseline and the main cost", async () => {
  const { find } = await open();

  await waitFor(() =>
    expect(find('[data-metric="lap_time_s"]').getAttribute("data-tone")).toBe("better"),
  );
  expect(find('[data-metric="v_max_mps"]').getAttribute("data-tone")).toBe("worse");
  expect(find('[data-metric="ay_max_g"]').getAttribute("data-tone")).toBe("same");
  expect(screen.getByTestId("main-cost").textContent).toContain("最高速");
});

test("keeps the backend status as the only status on the page", async () => {
  await open();

  await waitFor(() => expect(screen.getByRole("status").textContent).toContain("ok"));
});
