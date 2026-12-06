// The replay panel on the page. Canvas drawing is not looked at here: its
// commands are tested in playback_scene and playback_chart.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/preact";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { estimate, exampleCar, load, MINI_PARTS, TRACKS } from "./designer_helpers";
import { SQUARE, squareLap } from "./playback_helpers";

const PLAYER_KEY = "racebuilder.player_id";

let simulated: any[] = [];
const frames = new Map<number, (time: number) => void>();
let frameId = 0;

function frame(time: number) {
  const callbacks = [...frames.values()];
  frames.clear();
  callbacks.forEach((callback) => callback(time));
}

/** A server good enough for the page. */
async function serve({ budget = 500, lapStatus = 200 } = {}) {
  const car = await exampleCar();
  const older = structuredClone(car);
  older.tires.compound = "soft";
  const stored = (id: number, version: number, spec: any) => ({
    id,
    car_id: 3,
    version,
    spec_hash: `h${version}`,
    spec,
  });
  const routes: Record<string, unknown> = {
    "GET /api/health": { status: "ok" },
    "GET /api/parts": MINI_PARTS,
    "GET /api/design": { budget_limit: budget, default_car: car },
    "GET /api/tracks": TRACKS,
    "GET /api/tracks/composite": SQUARE,
    "POST /api/estimate": estimate(),
    "GET /api/cars": [{ id: 3, name: "舊車" }],
    "GET /api/cars/3/versions": [stored(11, 1, older), stored(12, 2, car)],
  };
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    const request = `${init?.method ?? "GET"} ${url}`;
    if (request === "POST /api/simulate") {
      const body = JSON.parse(init!.body as string);
      simulated.push(body);
      if (lapStatus !== 200) {
        const error = { code: "internal_error", message: "模擬壞掉了", details: [] };
        return new Response(JSON.stringify({ error }), { status: lapStatus });
      }
      const ghost = body.car.car_version_id !== undefined;
      const result = squareLap(ghost ? { t_s: [0, 2, 4, 6, 8] } : {});
      return new Response(
        JSON.stringify({ run_id: 1, cached: false, elapsed_ms: 1, result }),
        { status: 200 },
      );
    }
    const body = routes[request];
    return new Response(JSON.stringify(body ?? null), { status: body ? 200 : 404 });
  });
}

beforeEach(() => {
  simulated = [];
  frames.clear();
  localStorage.clear();
  vi.stubGlobal("requestAnimationFrame", (callback: (time: number) => void) => {
    frames.set(++frameId, callback);
    return frameId;
  });
  vi.stubGlobal("cancelAnimationFrame", (id: number) => void frames.delete(id));
  // jsdom has no canvas.
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  localStorage.clear();
});

async function open(options: Parameters<typeof serve>[0] = {}) {
  await serve(options);
  const { App } = await load("../src/App");
  const view = render(<App />);
  await screen.findByRole("heading", { level: 2, name: "動力單元" });
  const text = (testId: string) => screen.getByTestId(testId).textContent ?? "";
  return { ...view, text };
}

const button = (name: string) => screen.getByRole("button", { name }) as HTMLButtonElement;

async function runLap(options: Parameters<typeof serve>[0] = {}) {
  const page = await open(options);
  fireEvent.click(button("跑單圈"));
  await screen.findByRole("button", { name: "播放" });
  return page;
}

async function runWithGhost() {
  localStorage.setItem(PLAYER_KEY, "7");
  const page = await open();
  fireEvent.click(await screen.findByRole("button", { name: "載入 舊車" }));
  await screen.findByText("基準車：最後存檔或載入的版本");
  fireEvent.click(button("跑單圈"));
  await screen.findByTestId("readout-ghost");
  return page;
}

test("the page offers a replay of a lap", async () => {
  await open();

  expect(screen.getByRole("heading", { level: 2, name: "單圈回放" })).toBeTruthy();
  expect(button("跑單圈").disabled).toBe(false);
});

test("a car over budget cannot run a lap", async () => {
  await open({ budget: 100 });

  expect(button("跑單圈").disabled).toBe(true);
});

test("running a lap shows the track, the charts and the legend", async () => {
  const { text } = await runLap();

  expect(simulated).toHaveLength(1);
  expect(simulated[0]).toMatchObject({ test_type: "lap", fidelity: "full" });
  for (const name of ["俯視賽道", "速度對距離", "檔位對距離", "溫度對距離"]) {
    expect(screen.getByLabelText(name).tagName).toBe("CANVAS");
  }
  for (const word of ["加速", "煞車", "滑移", "滑行", "本車"]) {
    expect(text("replay-legend")).toContain(word);
  }
  expect(text("replay-time")).toContain("0.00 s / 4.00 s");
  expect(text("readout-car")).toContain("20.0 m/s");
  expect(text("lap-summary")).toContain("4.000");
  expect(screen.getByText(/胎溫過低/)).toBeTruthy();
});

test("every drawing is made as wide as its place on the page", async () => {
  const context = new Proxy({} as any, { get: (target, key) => target[key] ?? (() => {}) });
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(context);
  vi.spyOn(Element.prototype, "clientWidth", "get").mockReturnValue(500);

  await runLap();

  const widths = () =>
    ["俯視賽道", "速度對距離", "檔位對距離", "溫度對距離"].map(
      (name) => (screen.getByLabelText(name) as HTMLCanvasElement).width,
    );
  await waitFor(() => expect(widths()).toEqual([500, 500, 500, 500]));
});

test("without a saved car it says why there is no ghost", async () => {
  await runLap();

  expect(screen.getByText(/沒有幽靈車/)).toBeTruthy();
  expect(screen.queryByTestId("readout-ghost")).toBeNull();
});

test("dragging the timeline shows that moment", async () => {
  const { text } = await runLap();

  fireEvent.input(screen.getByLabelText("時間軸"), { target: { value: "1.5" } });

  await waitFor(() => expect(text("replay-time")).toContain("1.50 s"));
  expect(text("readout-car")).toContain("27.5 m/s");
  expect(text("readout-car")).toContain("4 檔");
  expect(text("readout-car")).toContain("煞車");
});

test("playing moves the time at the chosen rate", async () => {
  const { text } = await runLap();
  expect(button("5×").getAttribute("aria-pressed")).toBe("true");

  fireEvent.click(button("播放"));
  await screen.findByRole("button", { name: "暫停" });
  frame(0);
  frame(100);
  await waitFor(() => expect(text("replay-time")).toContain("0.50 s"));

  fireEvent.click(button("20×"));
  await waitFor(() => expect(button("20×").getAttribute("aria-pressed")).toBe("true"));
  frame(150);
  await waitFor(() => expect(text("replay-time")).toContain("1.50 s"));

  fireEvent.click(button("暫停"));
  expect(await screen.findByRole("button", { name: "播放" })).toBeTruthy();
});

test("the temperature chart shows one temperature at a time", async () => {
  await runLap();

  const select = screen.getByLabelText("溫度項目") as HTMLSelectElement;

  expect([...select.options].map((o) => o.value)).toEqual([
    "tire_temp_front_C",
    "tire_temp_rear_C",
    "engine_temp_C",
    "brake_temp_C",
  ]);
});

test("the previous version drives as a ghost and the difference is marked", async () => {
  const { text } = await runWithGhost();

  expect(simulated.map((r) => r.car.car_version_id)).toEqual([undefined, 11]);
  expect(text("replay-legend")).toContain("幽靈車");
  expect(text("replay-legend")).toContain("第 1 版");
  expect(text("replay-time")).toContain("/ 8.00 s");
  expect(text("largest-difference")).toContain("0–40 m");
  expect(text("largest-difference")).toContain("本車快 4.000 s");
  expect(text("lap-summary")).toContain("8.000");
});

test("a change after the run is pointed out", async () => {
  const { container } = await runLap();
  expect(screen.queryByText(/設計已改動/)).toBeNull();

  fireEvent.change(container.querySelector('[data-path="tires.compound"] select')!, {
    target: { value: "soft" },
  });

  expect(await screen.findByText(/設計已改動/)).toBeTruthy();
});

test("a lap that fails is reported", async () => {
  await open({ lapStatus: 500 });

  fireEvent.click(button("跑單圈"));

  await waitFor(() =>
    expect(screen.getByRole("alert").textContent).toContain("模擬壞掉了"),
  );
  expect(screen.queryByRole("button", { name: "播放" })).toBeNull();
});

test("the camera can follow the car", async () => {
  await runLap();
  expect(button("跟車").getAttribute("aria-pressed")).toBe("false");

  fireEvent.click(button("跟車"));

  await waitFor(() => expect(button("跟車").getAttribute("aria-pressed")).toBe("true"));
});
