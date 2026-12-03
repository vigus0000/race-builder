// Requests the designer sends, and how error bodies come back (contract 9.2).
import { expect, test, vi } from "vitest";

import { exampleCar, load } from "./designer_helpers";

async function setup(body: unknown = [], status = 200) {
  const { createApi, ApiFailure } = await load("../src/api/client");
  const fetchMock = vi.fn(async (_url: string, _init?: RequestInit) =>
    new Response(typeof body === "string" ? body : JSON.stringify(body), { status }),
  );
  return { api: createApi(fetchMock), fetchMock, ApiFailure };
}

/** The one request that was sent. */
function sent(fetchMock: any) {
  expect(fetchMock).toHaveBeenCalledTimes(1);
  const [url, init] = fetchMock.mock.calls[0];
  const headers = new Headers(init?.headers);
  return {
    url,
    method: init?.method ?? "GET",
    player: headers.get("X-Player-Id"),
    type: headers.get("Content-Type"),
    body: init?.body ? JSON.parse(init.body) : undefined,
  };
}

test.each([
  ["parts", "/api/parts"],
  ["design", "/api/design"],
  ["tracks", "/api/tracks"],
])("%s() reads %s", async (method, url) => {
  const { api, fetchMock } = await setup([{ some: "data" }]);

  await expect(api[method]()).resolves.toEqual([{ some: "data" }]);

  expect(sent(fetchMock)).toMatchObject({ url, method: "GET", player: null });
});

test("creating a player posts the name", async () => {
  const { api, fetchMock } = await setup({ id: 1, name: "alice" }, 201);

  await expect(api.createPlayer("alice")).resolves.toEqual({ id: 1, name: "alice" });

  expect(sent(fetchMock)).toMatchObject({
    url: "/api/players",
    method: "POST",
    type: "application/json",
    body: { name: "alice" },
  });
});

test("cars are listed and created for the player", async () => {
  const list = await setup([]);
  await list.api.listCars(3);
  expect(sent(list.fetchMock)).toMatchObject({ url: "/api/cars", method: "GET", player: "3" });

  const create = await setup({ id: 5, name: "x" }, 201);
  await create.api.createCar(3, "x");
  expect(sent(create.fetchMock)).toMatchObject({
    url: "/api/cars",
    method: "POST",
    player: "3",
    body: { name: "x" },
  });
});

test("versions are listed and saved under the car", async () => {
  const list = await setup([]);
  await list.api.listVersions(3, 5);
  expect(sent(list.fetchMock)).toMatchObject({ url: "/api/cars/5/versions", player: "3" });

  const car = await exampleCar();
  const save = await setup({ id: 1 }, 201);
  await save.api.saveVersion(3, 5, car);
  expect(sent(save.fetchMock)).toMatchObject({
    url: "/api/cars/5/versions",
    method: "POST",
    player: "3",
    body: car,
  });
});

test.each([
  [null, null],
  [3, "3"],
])("an estimate for player %s sends the matching header", async (playerId, header) => {
  const { api, fetchMock } = await setup({});
  const request = { car: await exampleCar(), base: null, track_slug: "composite" };

  await api.estimate(playerId, request);

  expect(sent(fetchMock)).toMatchObject({
    url: "/api/estimate",
    method: "POST",
    player: header,
    body: request,
  });
});

test("an error body becomes an ApiFailure", async () => {
  const error = {
    code: "validation_error",
    message: "超出預算",
    details: [{ path: "budget", reason: "花費超過預算" }],
  };
  const { api, ApiFailure } = await setup({ error }, 422);

  const failure = await api.parts().catch((e: unknown) => e);

  expect(failure).toBeInstanceOf(ApiFailure);
  expect(failure).toMatchObject({ status: 422, ...error });
});

test("an error without a contract body is still an ApiFailure", async () => {
  const { api, ApiFailure } = await setup("Bad Gateway", 502);

  const failure = await api.parts().catch((e: unknown) => e);

  expect(failure).toBeInstanceOf(ApiFailure);
  expect(failure).toMatchObject({ status: 502, details: [] });
});
