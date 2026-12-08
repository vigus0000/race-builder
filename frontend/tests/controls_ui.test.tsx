// The parts panels: one module at a time, readable values and explanations.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/preact";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { estimate, exampleCar, load, MINI_PARTS, TRACKS } from "./designer_helpers";

beforeEach(async () => {
  localStorage.clear();
  const car = await exampleCar();
  const routes: Record<string, unknown> = {
    "GET /api/health": { status: "ok" },
    "GET /api/parts": MINI_PARTS,
    "GET /api/design": { budget_limit: 500, default_car: car },
    "GET /api/tracks": TRACKS,
    "POST /api/estimate": estimate(),
  };
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    const body = routes[`${init?.method ?? "GET"} ${url}`];
    return new Response(JSON.stringify(body ?? null), { status: body ? 200 : 404 });
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function open() {
  const { App } = await load("../src/App");
  const view = render(<App />);
  await screen.findByRole("heading", { level: 2, name: "動力單元" });
  const field = (path: string) => view.container.querySelector<HTMLElement>(`[data-path="${path}"]`)!;
  return { ...view, field };
}

const button = (name: string) => screen.getByRole("button", { name }) as HTMLButtonElement;

test("one module is chosen at a time", async () => {
  const { container } = await open();
  const active = () => [...container.querySelectorAll(".module.active h2")].map((h) => h.textContent);
  expect(active()).toEqual(["動力單元"]);

  fireEvent.click(button("輪胎與煞車"));

  await waitFor(() => expect(active()).toEqual(["輪胎與煞車"]));
  expect(button("輪胎與煞車").getAttribute("aria-pressed")).toBe("true");
  expect(button("動力單元").getAttribute("aria-pressed")).toBe("false");
});

test("every setting can be opened to read what it does", async () => {
  const { container } = await open();

  for (const element of container.querySelectorAll<HTMLElement>("[data-path]")) {
    const details = element.querySelector("details");
    expect(details?.querySelector("summary")?.textContent, element.dataset.path).toContain("說明");
    expect(details!.textContent, element.dataset.path).toContain("對圈速的影響");
  }
});

test("a value is typed in the unit it is shown in", async () => {
  const { field } = await open();
  const box = () => field("power_unit.ers_power_W").querySelector<HTMLInputElement>('input[type="number"]')!;
  const slider = () => field("power_unit.ers_power_W").querySelector<HTMLInputElement>('input[type="range"]')!;
  expect(box().value).toBe("120");
  expect(field("power_unit.ers_power_W").textContent).toContain("kW");

  fireEvent.change(box(), { target: { value: "200" } });

  await waitFor(() => expect(slider().value).toBe("200000"));
});

test("the buttons step a value, and it can be put back to the baseline", async () => {
  const { field } = await open();
  const box = () => field("power_unit.boost_ratio").querySelector<HTMLInputElement>('input[type="number"]')!;
  expect(within(field("power_unit.boost_ratio")).queryByRole("button", { name: /還原/ })).toBeNull();

  fireEvent.click(button("增壓比 增加"));
  await waitFor(() => expect(box().value).toBe("3.05"));
  expect(field("power_unit.boost_ratio").textContent).toContain("基準 3");

  fireEvent.click(button("增壓比 減少"));
  fireEvent.click(button("增壓比 減少"));
  await waitFor(() => expect(box().value).toBe("2.95"));

  fireEvent.click(button("增壓比 還原基準"));
  await waitFor(() => expect(box().value).toBe("3"));
});

test("a step stops at the end of the range", async () => {
  const { field } = await open();
  const slider = field("power_unit.boost_ratio").querySelector<HTMLInputElement>('input[type="range"]')!;
  fireEvent.input(slider, { target: { value: "4" } });

  await waitFor(() => expect(button("增壓比 增加").disabled).toBe(true));
});

test("each setting shows what it costs now", async () => {
  const { field } = await open();

  // boost 3 in 1 to 4, 150 at the top
  expect(field("power_unit.boost_ratio").textContent).toContain("花費 100");
});
