// A camera that follows the car (docs/decisions/0011). Drawing commands only.
import { expect, test } from "vitest";

import { load } from "./designer_helpers";
import { SQUARE, squareLap } from "./playback_helpers";

async function draw(input: Record<string, unknown>) {
  const { trackScene, FOLLOW_SPAN_M } = await load("../src/playback/scene");
  const { THEMES } = await load("../src/playback/theme");
  const commands: any[] = trackScene({
    track: SQUARE,
    width: 600,
    height: 400,
    t_s: 0,
    ghost: null,
    follow: true,
    theme: THEMES.light,
    ...input,
  });
  const one = (role: string) => commands.find((c) => c.role === role);
  return { one, span: FOLLOW_SPAN_M as number };
}

test("the car stays in the middle of the view", async () => {
  for (const t_s of [0, 0.5, 1.7, 3.2]) {
    const { one } = await draw({ car: squareLap(), t_s });

    expect(one("car")).toMatchObject({ x: 300, y: 200 });
  }
});

test("the view is a fixed number of metres wide, with y pointing up", async () => {
  const { one, span } = await draw({ car: squareLap() });
  const px = 600 / span;

  // The car is at the corner (0, 0); the square runs 10 m right and 10 m up.
  expect(span).toBeGreaterThan(0);
  expect(one("track").points).toEqual([
    [300, 200],
    [300 + 10 * px, 200],
    [300 + 10 * px, 200 - 10 * px],
    [300, 200 - 10 * px],
  ]);
});

test("the ghost is drawn where it is beside the car", async () => {
  const ghost = squareLap({ t_s: [0, 2, 4, 6, 8] });

  const { one, span } = await draw({ car: squareLap(), ghost, t_s: 1 });

  // The car is at (10, 0) and the ghost at (5, 0).
  expect(one("ghost")).toMatchObject({ x: 300 - (5 * 600) / span, y: 200 });
});

test("without following, the whole track is in the view", async () => {
  const { one } = await draw({ car: squareLap(), follow: false, t_s: 1 });

  expect(one("car").x).not.toBe(300);
});
