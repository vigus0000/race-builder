// The top view as a list of drawing commands; no pixels are compared.
import { expect, test } from "vitest";

import { load } from "./designer_helpers";
import { SQUARE, squareLap } from "./playback_helpers";

const sceneModule = () => load("../src/playback/scene");
const themeModule = () => load("../src/playback/theme");

// On a 220 x 120 view with padding 10 the square is drawn 100 px wide in the
// middle, with y pointing up.
const VIEW = { track: SQUARE, width: 220, height: 120, padding: 10 };
const AT: Record<number, [number, number]> = {
  0: [60, 110],
  5: [110, 110],
  10: [160, 110],
  15: [160, 60],
  20: [160, 10],
  25: [110, 10],
  30: [60, 10],
};

async function draw(input: Record<string, unknown>) {
  const { trackScene } = await sceneModule();
  const { THEMES } = await themeModule();
  const theme = THEMES.light;
  const commands: any[] = trackScene({ ...VIEW, theme, ghost: null, t_s: 0, ...input });
  const of = (role: string) => commands.filter((c) => c.role === role);
  const one = (role: string) => {
    expect(of(role), role).toHaveLength(1);
    return of(role)[0];
  };
  return { commands, of, one, theme };
}

test("a track is fitted with its shape kept and y pointing up", async () => {
  const { fitTrack } = await sceneModule();

  const project = fitTrack(SQUARE, 220, 120, 10);

  expect(project(0, 0)).toEqual([60, 110]);
  expect(project(10, 10)).toEqual([160, 10]);
});

test("the track is a closed line through its samples, with a start mark", async () => {
  const { one } = await draw({ car: squareLap() });

  expect(one("track")).toMatchObject({
    kind: "path",
    closed: true,
    points: [AT[0], AT[10], AT[20], AT[30]],
  });
  expect(one("start")).toBeTruthy();
});

test("the car is a dot on the track at the distance reached", async () => {
  const { one } = await draw({ car: squareLap(), t_s: 1.5 });

  expect(one("car")).toMatchObject({ kind: "circle", x: AT[15][0], y: AT[15][1] });
  expect(one("car").r).toBeGreaterThanOrEqual(4);
});

test("the position comes from the track, not from the samples", async () => {
  const elsewhere = Array(5).fill(999);

  const { one } = await draw({ car: squareLap({ x_m: elsewhere, y_m: elsewhere }), t_s: 0.5 });

  expect(one("car")).toMatchObject({ x: AT[5][0], y: AT[5][1] });
});

test.each([
  [0.5, 1, "加速"],
  [1.5, 2, "煞車"],
  [2.5, 3, "滑移"],
  [3.5, 0, "滑行"],
])("at %s s the car shows drive state %s (%s)", async (t, state, label) => {
  const { one, theme } = await draw({ car: squareLap(), t_s: t });

  expect(one("car").fill).toBe(theme.states[state]);
  expect(one("car-label").text).toBe(label);
});

test("the four states have four colors", async () => {
  const { THEMES } = await themeModule();

  for (const theme of [THEMES.light, THEMES.dark]) {
    expect(new Set(theme.states).size).toBe(4);
    expect(theme.states).not.toContain(theme.ghost);
  }
});

test("there is no trail before the car has moved", async () => {
  const { of } = await draw({ car: squareLap(), t_s: 0 });

  expect(of("trail")).toEqual([]);
});

test("the trail covers the last three seconds, colored by state", async () => {
  const { TRAIL_S } = await sceneModule();
  const lap = squareLap({ t_s: [0, 2, 4, 6, 8], drive_state: [1, 1, 2, 3, 0] });

  const { of, theme } = await draw({ car: lap, t_s: 5 });

  expect(TRAIL_S).toBe(3);
  expect(of("trail").map((c) => [c.stroke, c.points])).toEqual([
    [theme.states[1], [AT[10], AT[20]]],
    [theme.states[2], [AT[20], AT[25]]],
  ]);
});

test("neighbouring segments in the same state are one line", async () => {
  const lap = squareLap({ drive_state: [1, 1, 1, 1, 1] });

  const { of } = await draw({ car: lap, t_s: 2.5 });

  expect(of("trail")).toHaveLength(1);
  expect(of("trail")[0].points).toEqual([AT[0], AT[10], AT[20], AT[25]]);
});

test("the ghost is a ring of one color, drawn under the car", async () => {
  const ghost = squareLap({ t_s: [0, 2, 4, 6, 8] });

  const { commands, one, theme } = await draw({ car: squareLap(), ghost, t_s: 1 });

  expect(one("ghost")).toMatchObject({
    kind: "circle",
    x: AT[5][0],
    y: AT[5][1],
    fill: null,
    stroke: theme.ghost,
  });
  expect(commands.indexOf(one("ghost"))).toBeLessThan(commands.indexOf(one("car")));
});

test("the ghost leaves a trail in its own color", async () => {
  const ghost = squareLap({ drive_state: [1, 2, 3, 0, 1] });

  const { of, theme } = await draw({ car: squareLap(), ghost, t_s: 2.5 });

  expect(of("ghost-trail").length).toBeGreaterThan(0);
  expect(new Set(of("ghost-trail").map((c) => c.stroke))).toEqual(new Set([theme.ghost]));
});

test("without a ghost nothing of it is drawn", async () => {
  const { of } = await draw({ car: squareLap(), t_s: 2 });

  expect([...of("ghost"), ...of("ghost-trail")]).toEqual([]);
});

test("a car that has finished waits at the line", async () => {
  const ghost = squareLap({ t_s: [0, 2, 4, 6, 8] });

  const { one, of } = await draw({ car: squareLap(), ghost, t_s: 7 });

  expect(one("car")).toMatchObject({ x: AT[0][0], y: AT[0][1] });
  expect(of("trail")).toEqual([]);
  // 35 m along: halfway down the fourth side.
  expect(one("ghost")).toMatchObject({ x: 60, y: 60 });
});

test("drawing changes nothing", async () => {
  const car = squareLap();

  await draw({ car, t_s: 2 });

  expect(car).toEqual(squareLap());
});
