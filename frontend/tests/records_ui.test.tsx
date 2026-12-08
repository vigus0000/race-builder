// Saving a lap from the page and driving it again as a ghost.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/preact";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { estimate, exampleCar, load, MINI_PARTS, TRACKS } from "./designer_helpers";
import { SQUARE, squareLap } from "./playback_helpers";

let simulated: any[] = [];

beforeEach(async () => {
  simulated = [];
  localStorage.clear();
  vi.stubGlobal("requestAnimationFrame", () => 1);
  vi.stubGlobal("cancelAnimationFrame", () => {});
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  const car = await exampleCar();
  const routes: Record<string, unknown> = {
    "GET /api/health": { status: "ok" },
    "GET /api/parts": MINI_PARTS,
    "GET /api/design": { budget_limit: 500, default_car: car },
    "GET /api/tracks": TRACKS,
    "GET /api/tracks/composite": SQUARE,
    "POST /api/estimate": estimate(),
  };
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    const request = `${init?.method ?? "GET"} ${url}`;
    if (request === "POST /api/simulate") {
      const body = JSON.parse(init!.body as string);
      simulated.push(body);
      const seconds = body.car.tires.compound === "soft" ? 3.5 : 4;
      const result = squareLap({ t_s: [0, 1, 2, 3, seconds] });
      return new Response(JSON.stringify({ run_id: 1, cached: false, elapsed_ms: 1, result }));
    }
    const body = routes[request];
    return new Response(JSON.stringify(body ?? null), { status: body ? 200 : 404 });
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  localStorage.clear();
});

const button = (name: string) => screen.getByRole("button", { name }) as HTMLButtonElement;

async function runAndSave() {
  const { App } = await load("../src/App");
  const view = render(<App />);
  await screen.findByRole("heading", { level: 2, name: "動力單元" });
  fireEvent.click(button("跑單圈"));
  fireEvent.click(await screen.findByRole("button", { name: "儲存這次紀錄" }));
  await screen.findByTestId("records");
  const compound = (value: string) =>
    fireEvent.change(view.container.querySelector('[data-path="tires.compound"] select')!, {
      target: { value },
    });
  return { ...view, compound };
}

test("a saved lap is listed with its time", async () => {
  await runAndSave();

  const table = within(screen.getByTestId("records"));
  expect((table.getByLabelText("紀錄名稱") as HTMLInputElement).value).toBe("紀錄 1");
  expect(table.getByText("4.000")).toBeTruthy();
  expect(button("已儲存").disabled).toBe(true);
});

test("the list shows what differs from the design on screen", async () => {
  const { compound } = await runAndSave();

  compound("soft");

  await waitFor(() =>
    expect(screen.getByTestId("records").textContent).toContain("輪胎配方：中性胎（目前 軟胎）"),
  );
});

test("a chosen record drives as a ghost on the next lap", async () => {
  const { compound } = await runAndSave();
  compound("soft");
  fireEvent.click(screen.getByLabelText("紀錄 1 當幽靈車"));
  simulated = [];

  fireEvent.click(button("跑單圈"));

  await screen.findByTestId("readout-ghost");
  expect(simulated.map((r) => r.car.tires.compound)).toEqual(["soft", "medium"]);
  expect(screen.getByTestId("replay-legend").textContent).toContain("紀錄 1");
  // 3.5 s now against 4 s saved
  expect(screen.getByTestId("records").textContent).toContain("+0.500");
});

test("a record can be deleted", async () => {
  await runAndSave();

  fireEvent.click(button("刪除 紀錄 1"));

  await waitFor(() => expect(screen.queryByTestId("records")).toBeNull());
});
