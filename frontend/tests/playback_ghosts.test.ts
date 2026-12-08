// Saved designs drive as ghosts.
import { expect, test, vi } from "vitest";

import { exampleCar, load } from "./designer_helpers";
import { SQUARE, squareLap } from "./playback_helpers";

async function setup() {
  const { createReplay } = await load("../src/playback/replay");
  const car = await exampleCar();
  const design = (compound: string) => {
    const spec = structuredClone(car);
    spec.tires.compound = compound;
    return spec;
  };
  const api = {
    track: vi.fn(async () => SQUARE),
    listVersions: vi.fn(async (): Promise<any[]> => []),
    simulate: vi.fn(async (_player: number | null, request: any): Promise<any> => {
      if (request.car.tires?.compound === "broken") throw new Error("壞掉");
      return {
        run_id: 1,
        cached: false,
        elapsed_ms: 1,
        result: squareLap({}, { spec_hash: request.car.tires.compound }),
      };
    }),
  };
  const replay = createReplay({ api });
  const request = { spec: car, playerId: null, carId: null, trackSlug: "composite" };
  return { replay, api, request, design };
}

test("each chosen design is simulated and the first one is the comparison", async () => {
  const { replay, api, request, design } = await setup();
  const ghosts = [
    { label: "紀錄 1", spec: design("soft") },
    { label: "紀錄 2", spec: design("hard") },
  ];

  await replay.run({ ...request, ghosts });

  const state = replay.getState();
  expect(api.simulate).toHaveBeenCalledTimes(3);
  expect(api.listVersions).not.toHaveBeenCalled();
  expect(state.ghost?.spec_hash).toBe("soft");
  expect(state.ghostLabel).toBe("紀錄 1");
  expect(state.others.map((o: any) => [o.label, o.lap.spec_hash])).toEqual([["紀錄 2", "hard"]]);
});

test("a design that cannot be run is named and the others still drive", async () => {
  const { replay, request, design } = await setup();
  const ghosts = [
    { label: "紀錄 1", spec: design("broken") },
    { label: "紀錄 2", spec: design("hard") },
  ];

  await replay.run({ ...request, ghosts });

  const state = replay.getState();
  expect(state.status).toBe("ready");
  expect(state.ghostLabel).toBe("紀錄 2");
  expect(state.others).toEqual([]);
  expect(state.ghostNote).toContain("紀錄 1");
});

test("the other ghosts are drawn on the track with their numbers", async () => {
  const { trackScene } = await load("../src/playback/scene");
  const { THEMES } = await load("../src/playback/theme");
  const lap = squareLap();

  const commands = trackScene({
    track: SQUARE,
    width: 200,
    height: 200,
    t_s: 1,
    car: lap,
    ghost: lap,
    others: [
      { car: lap, color: THEMES.light.others[0], number: 2 },
      { car: lap, color: THEMES.light.others[1], number: 3 },
    ],
    theme: THEMES.light,
  });

  const circles = commands.filter((c: any) => c.role === "other-ghost");
  expect(circles.map((c: any) => c.stroke)).toEqual([...THEMES.light.others]);
  const numbers = commands.filter((c: any) => c.role === "ghost-number").map((c: any) => c.text);
  expect(numbers).toEqual(["1", "2", "3"]);
});

test("a single ghost needs no number", async () => {
  const { trackScene } = await load("../src/playback/scene");
  const { THEMES } = await load("../src/playback/theme");
  const lap = squareLap();

  const commands = trackScene({
    track: SQUARE, width: 200, height: 200, t_s: 1, car: lap, ghost: lap, theme: THEMES.light,
  });

  expect(commands.some((c: any) => c.role === "ghost-number")).toBe(false);
});
