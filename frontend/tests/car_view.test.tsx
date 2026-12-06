// The 3D panel and the livery editor on the page. There is no WebGL here.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/preact";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { estimate, exampleCar, load, MINI_PARTS, TRACKS } from "./designer_helpers";

let estimated: any[] = [];

async function serve() {
  const car = await exampleCar();
  const routes: Record<string, unknown> = {
    "GET /api/health": { status: "ok" },
    "GET /api/parts": MINI_PARTS,
    "GET /api/design": { budget_limit: 500, default_car: car },
    "GET /api/tracks": TRACKS,
    "POST /api/estimate": estimate(),
  };
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    const request = `${init?.method ?? "GET"} ${url}`;
    if (request === "POST /api/estimate") estimated.push(JSON.parse(init!.body as string));
    const body = routes[request];
    return new Response(JSON.stringify(body ?? null), { status: body ? 200 : 404 });
  });
}

beforeEach(() => {
  estimated = [];
  localStorage.clear();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function open() {
  await serve();
  const { App } = await load("../src/App");
  const view = render(<App />);
  await screen.findByRole("heading", { level: 2, name: "動力單元" });
  const input = (label: string) => screen.getByLabelText(label) as HTMLInputElement;
  const color = (path: string) =>
    view.container.querySelector<HTMLInputElement>(`[data-path="${path}"] input[type="color"]`)!;
  const type = (label: string, value: string) =>
    fireEvent.change(input(label), { target: { value } });
  const lastCar = () => estimated[estimated.length - 1]?.car;
  return { ...view, input, color, type, lastCar };
}

test("without WebGL the 3D panel says so and the page still works", async () => {
  await open();

  expect(screen.getByRole("heading", { level: 2, name: "3D 車體" })).toBeTruthy();
  expect(await screen.findByText(/無法顯示 3D/)).toBeTruthy();
});

test("the livery editor shows the colors as codes and the number", async () => {
  const { input } = await open();

  expect(input("主色色碼").value).toBe("#d4202a");
  expect(input("副色色碼").value).toBe("#111111");
  expect(input("車號").value).toBe("7");
});

test("a typed color code paints the car", async () => {
  const { type, color, input, lastCar } = await open();

  type("主色色碼", "#00FF00");

  await waitFor(() => expect(color("livery.primary_color").value).toBe("#00ff00"));
  expect(input("主色色碼").value).toBe("#00ff00");
  await waitFor(() => expect(lastCar()?.livery.primary_color).toBe("#00ff00"));
});

test("a color code that is not one is pointed out and not applied", async () => {
  const { type, color } = await open();

  type("副色色碼", "#12");

  expect(await screen.findByText(/色碼要像 #1a2b3c/)).toBeTruthy();
  expect(color("livery.secondary_color").value).toBe("#111111");
});

test("a car number between 0 and 99 is taken", async () => {
  const { type, lastCar } = await open();

  type("車號", "42");

  await waitFor(() => expect(lastCar()?.livery.number).toBe(42));
});

test.each(["100", "1.5", "-3"])("the car number %s is refused", async (raw) => {
  const { type, lastCar } = await open();

  type("車號", raw);

  expect(await screen.findByText(/車號要是 0 到 99 的整數/)).toBeTruthy();
  expect(lastCar()?.livery.number ?? 7).toBe(7);
});

test("a pattern is chosen from the catalog's list", async () => {
  const { container, lastCar } = await open();

  fireEvent.change(container.querySelector('[data-path="livery.pattern"] select')!, {
    target: { value: "stripe" },
  });

  await waitFor(() => expect(lastCar()?.livery.pattern).toBe("stripe"));
});
