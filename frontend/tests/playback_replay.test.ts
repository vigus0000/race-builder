// Fetching a replay: the track, the lap of the design, and the ghost.
import { expect, test, vi } from "vitest";

import { exampleCar, load } from "./designer_helpers";
import { makeLap, SQUARE, squareLap } from "./playback_helpers";

const replayModule = () => load("../src/playback/replay");

function version(id: number, number: number, spec: any) {
  return { id, car_id: 3, version: number, spec_hash: `h${number}`, spec };
}

async function setup() {
  const { createReplay } = await replayModule();
  const { ApiFailure } = await load("../src/api/client");
  const car = await exampleCar();
  const older = structuredClone(car);
  older.tires.compound = "soft";
  const api = {
    track: vi.fn(async (_slug: string) => SQUARE),
    listVersions: vi.fn(async (_player: number, _car: number): Promise<any[]> => [
      version(11, 1, older),
      version(12, 2, car),
    ]),
    simulate: vi.fn(async (_player: number | null, request: any): Promise<any> => ({
      run_id: 1,
      cached: false,
      elapsed_ms: 1,
      result: squareLap({}, { spec_hash: request.car.car_version_id ? "ghost" : "design" }),
    })),
  };
  const replay = createReplay({ api });
  const request = { spec: car, playerId: 7, carId: 3, trackSlug: "composite" };
  const refuse = (status: number, message = "伺服器拒絕") =>
    new ApiFailure(status, "refused", message, []);
  return { replay, api, car, older, request, refuse };
}

test("the previous version is the newest one with a different design", async () => {
  const { previousVersion } = await replayModule();
  const car = await exampleCar();
  const first = structuredClone(car);
  first.tires.compound = "hard";
  const second = structuredClone(car);
  second.tires.compound = "soft";
  const versions = [version(1, 1, first), version(2, 2, second), version(3, 3, car)];

  expect(previousVersion(versions, car)?.id).toBe(2);
  expect(previousVersion(versions, second)?.id).toBe(3);
});

test("paint and the order of keys do not make a design different", async () => {
  const { previousVersion } = await replayModule();
  const car = await exampleCar();
  const repainted = Object.fromEntries(Object.entries(structuredClone(car)).reverse()) as any;
  repainted.livery.number = (car.livery.number + 1) % 100;

  expect(previousVersion([version(1, 1, repainted)], car)).toBeNull();
  expect(previousVersion([], car)).toBeNull();
});

test("a run loads the track and simulates a full lap of the design", async () => {
  const { replay, api, car, request } = await setup();

  await replay.run({ ...request, carId: null });

  expect(api.track).toHaveBeenCalledWith("composite");
  expect(api.simulate).toHaveBeenCalledTimes(1);
  expect(api.simulate).toHaveBeenCalledWith(7, {
    car,
    test_type: "lap",
    fidelity: "full",
    track_slug: "composite",
  });
  expect(replay.getState()).toMatchObject({
    status: "ready",
    track: SQUARE,
    ghost: null,
    spec: car,
    error: null,
  });
  expect(replay.getState().car.spec_hash).toBe("design");
});

test.each([
  ["no saved car", { carId: null }],
  ["no player", { playerId: null }],
])("with %s there is no ghost, and the reason is given", async (_name, change) => {
  const { replay, api, request } = await setup();

  await replay.run({ ...request, ...change });

  expect(api.listVersions).not.toHaveBeenCalled();
  expect(replay.getState().ghost).toBeNull();
  expect(replay.getState().ghostNote).toContain("沒有幽靈車");
});

test("the ghost is the previous version of the car", async () => {
  const { replay, api, request } = await setup();

  await replay.run(request);

  expect(api.listVersions).toHaveBeenCalledWith(7, 3);
  expect(api.simulate).toHaveBeenLastCalledWith(7, {
    car: { car_version_id: 11 },
    test_type: "lap",
    fidelity: "full",
    track_slug: "composite",
  });
  expect(replay.getState().ghost.spec_hash).toBe("ghost");
  expect(replay.getState()).toMatchObject({ ghostLabel: "第 1 版", ghostNote: null });
});

test("without a different version there is no ghost", async () => {
  const { replay, api, car, request } = await setup();
  api.listVersions.mockResolvedValue([version(12, 1, car)]);

  await replay.run(request);

  expect(api.simulate).toHaveBeenCalledTimes(1);
  expect(replay.getState()).toMatchObject({ status: "ready", ghost: null });
  expect(replay.getState().ghostNote).toContain("沒有幽靈車");
});

test("a ghost that cannot be tested leaves the replay of the design", async () => {
  const { replay, api, request, refuse } = await setup();
  const design = await api.simulate(7, { car: {} });
  api.simulate
    .mockResolvedValueOnce(design)
    .mockRejectedValueOnce(refuse(422, "超出預算或零件目錄的車不能測試"));

  await replay.run(request);

  expect(replay.getState()).toMatchObject({ status: "ready", ghost: null, error: null });
  expect(replay.getState().ghostNote).toContain("超出預算或零件目錄的車不能測試");
});

test("a lap that fails is reported and nothing old is shown", async () => {
  const { replay, api, request, refuse } = await setup();
  await replay.run(request);
  api.simulate.mockRejectedValue(refuse(500, "壞掉了"));

  await replay.run(request);

  expect(replay.getState()).toMatchObject({ status: "error", car: null, ghost: null });
  expect(replay.getState().error.message).toBe("壞掉了");
});

test("the state is loading while the laps run, and listeners are told", async () => {
  const { replay, request } = await setup();
  const seen: string[] = [];
  replay.subscribe(() => seen.push(replay.getState().status));

  const running = replay.run(request);
  expect(replay.getState().status).toBe("loading");
  await running;

  expect(seen[0]).toBe("loading");
  expect(seen[seen.length - 1]).toBe("ready");
});

test("only the latest run is shown", async () => {
  const { replay, api, request } = await setup();
  let finishSlow!: (response: any) => void;
  api.simulate.mockImplementationOnce(() => new Promise((resolve) => (finishSlow = resolve)));
  const slow = replay.run({ ...request, carId: null });
  await vi.waitFor(() => expect(api.simulate).toHaveBeenCalled());

  await replay.run({ ...request, carId: null });
  finishSlow({ result: makeLap({ s_m: [0, 40], t_s: [0, 9] }, { spec_hash: "stale" }) });
  await slow;

  expect(replay.getState().car.spec_hash).toBe("design");
});

test("the client reads a track and posts a simulation", async () => {
  const { createApi } = await load("../src/api/client");
  const calls: any[] = [];
  const api = createApi(async (url: string, init?: RequestInit) => {
    calls.push([url, init?.method ?? "GET", init?.headers, init?.body]);
    return new Response("{}", { status: 200 });
  });
  const request = { car: { car_version_id: 11 }, test_type: "lap", fidelity: "full" };

  await api.track("composite");
  await api.simulate(7, request);

  expect(calls[0].slice(0, 2)).toEqual(["/api/tracks/composite", "GET"]);
  expect(calls[1].slice(0, 2)).toEqual(["/api/simulate", "POST"]);
  expect(calls[1][2]).toMatchObject({ "X-Player-Id": "7" });
  expect(JSON.parse(calls[1][3])).toEqual(request);
});
