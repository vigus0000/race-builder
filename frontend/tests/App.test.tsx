import { cleanup, render, screen, waitFor } from "@testing-library/preact";
import type { FunctionComponent } from "preact";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

// Loaded inside each test so that every test reports its own result.
async function loadApp(): Promise<FunctionComponent> {
  const path = "../src/App";
  const module = await import(/* @vite-ignore */ path);
  return module.App;
}

const fetchMock = vi.fn();

beforeEach(() => {
  fetchMock.mockReset();
  // A value the real backend never sends, so a hard-coded "ok" cannot pass.
  fetchMock.mockResolvedValue(
    new Response(JSON.stringify({ status: "mock-status" }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    }),
  );
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("renders the title", async () => {
  const App = await loadApp();

  render(<App />);

  expect(
    screen.getByRole("heading", { level: 1, name: "F1 非正常賽車設計模擬遊戲" }),
  ).toBeTruthy();
});

test("requests /api/health", async () => {
  const App = await loadApp();

  render(<App />);

  await waitFor(() => expect(fetchMock).toHaveBeenCalled());
  expect(fetchMock.mock.calls[0][0]).toBe("/api/health");
});

test("shows the status returned by /api/health", async () => {
  const App = await loadApp();

  render(<App />);

  await waitFor(() =>
    expect(screen.getByRole("status").textContent).toContain("mock-status"),
  );
});
