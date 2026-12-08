// The reliability rows of the replay (docs/decisions/0010).
import { cleanup, fireEvent, render, screen } from "@testing-library/preact";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { estimate, exampleCar, load, MINI_PARTS, TRACKS } from "./designer_helpers";
import { SQUARE, squareLap } from "./playback_helpers";

beforeEach(() => {
  localStorage.clear();
  vi.stubGlobal("requestAnimationFrame", () => 1);
  vi.stubGlobal("cancelAnimationFrame", () => {});
  // jsdom has no canvas.
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

async function runLap(extra: object) {
  const car = await exampleCar();
  const routes: Record<string, unknown> = {
    "GET /api/health": { status: "ok" },
    "GET /api/parts": MINI_PARTS,
    "GET /api/design": { budget_limit: 500, default_car: car },
    "GET /api/tracks": TRACKS,
    "GET /api/tracks/composite": SQUARE,
    "POST /api/estimate": estimate(),
    "POST /api/simulate": { run_id: 1, cached: false, elapsed_ms: 1, result: squareLap({}, extra) },
  };
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    const body = routes[`${init?.method ?? "GET"} ${url}`];
    return new Response(JSON.stringify(body ?? null), { status: body ? 200 : 404 });
  });
  const { App } = await load("../src/App");
  render(<App />);
  await screen.findByRole("heading", { level: 2, name: "動力單元" });
  fireEvent.click(screen.getByRole("button", { name: "跑單圈" }));
  await screen.findByRole("button", { name: "播放" });
  const rows = [...screen.getByTestId("lap-summary").querySelectorAll("tr")].map((row) =>
    [...row.querySelectorAll("td")].map((cell) => cell.textContent),
  );
  return (name: string) => rows.find((cells) => cells[0] === name)?.[1];
}

test("the summary tells reliability apart from damage on this lap", async () => {
  const value = await runLap({
    reliability_index: 0.72,
    retirement_risk: 0.25,
    reliability_parts: {
      engine_thermal: 0.8,
      engine_mechanical: 0.9,
      tyre_front: 1,
      tyre_rear: 0.95,
    },
    tyre_life_front_m: 412_300,
    tyre_life_rear_m: 168_000,
    pit_stops: 2,
    warnings: [{ code: "tyre_wear", at_s_m: null, severity: "warn" }],
  });

  expect(value("可靠度")).toBe("0.720");
  expect(value("引擎熱")).toBe("0.800");
  expect(value("引擎機械")).toBe("0.900");
  expect(value("本圈受損程度")).toBe("0.250");
  expect(screen.queryByText("退賽風險")).toBeNull();
  expect(value("前胎耐久")).toBe("1.000");
  expect(value("後胎耐久")).toBe("0.950");
  expect(value("前胎壽（km）")).toBe("412");
  expect(value("後胎壽（km）")).toBe("168");
  expect(value("停站次數")).toBe("2");
  expect(screen.getByText(/輪胎撐不到換胎/)).toBeTruthy();
});

test("a lap without a tyre life leaves those rows out", async () => {
  const value = await runLap({ tyre_life_front_m: null, tyre_life_rear_m: null });

  expect(value("前胎壽（km）")).toBeUndefined();
  expect(value("後胎壽（km）")).toBeUndefined();
});
