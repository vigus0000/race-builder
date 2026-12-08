// The playback clock, and its requestAnimationFrame driver.
import { expect, test, vi } from "vitest";

import { load } from "./designer_helpers";

const playerModule = () => load("../src/playback/player");

/** Frames that only happen when the test says so; time is in milliseconds. */
function fakeFrames() {
  const waiting = new Map<number, (time: number) => void>();
  let id = 0;
  return {
    waiting,
    requestFrame: (callback: (time: number) => void) => {
      waiting.set(++id, callback);
      return id;
    },
    cancelFrame: (handle: number) => void waiting.delete(handle),
    frame(time: number) {
      const callbacks = [...waiting.values()];
      waiting.clear();
      callbacks.forEach((callback) => callback(time));
    },
  };
}

async function playback(duration = 66) {
  const { createPlayback } = await playerModule();
  const frames = fakeFrames();
  const player = createPlayback({
    requestFrame: frames.requestFrame,
    cancelFrame: frames.cancelFrame,
  });
  player.load(duration);
  return { player, frames };
}

const time = (player: any) => player.getState().t_s;

test("time advances as fast as real time while playing", async () => {
  const { advance } = await playerModule();
  const state = { t_s: 1, duration_s: 66, playing: true };

  expect(advance(state, 0.5)).toEqual({ ...state, t_s: 1.5 });
  expect(advance({ ...state, playing: false }, 0.5)).toEqual({ ...state, playing: false });
});

test("the clock stops at the end", async () => {
  const { advance } = await playerModule();

  expect(advance({ t_s: 65.5, duration_s: 66, playing: true }, 1)).toEqual({
    t_s: 66,
    duration_s: 66,
    playing: false,
  });
});

test("loading waits at the start", async () => {
  const { player, frames } = await playback();

  expect(player.getState()).toEqual({ t_s: 0, duration_s: 66, playing: false });
  expect(frames.waiting.size).toBe(0);
});

test("the first frame after play only starts the clock", async () => {
  const { player, frames } = await playback();

  player.play();
  frames.frame(5000);
  expect(time(player)).toBe(0);
  frames.frame(5100);

  expect(time(player)).toBeCloseTo(0.1, 9);
  expect(frames.waiting.size).toBe(1);
});

test("a long gap between frames counts as a quarter second", async () => {
  const { player, frames } = await playback();
  player.play();
  frames.frame(0);

  frames.frame(60_000);

  expect(time(player)).toBeCloseTo(0.25, 9);
});

test("pause stops the frames, and playing again does not jump", async () => {
  const { player, frames } = await playback();
  player.play();
  frames.frame(0);
  frames.frame(100);

  player.pause();
  expect(frames.waiting.size).toBe(0);
  expect(player.getState().playing).toBe(false);

  player.play();
  frames.frame(9000);
  expect(time(player)).toBeCloseTo(0.1, 9);
});

test("toggle plays and pauses, with one pending frame at most", async () => {
  const { player, frames } = await playback();

  player.toggle();
  player.play();
  expect(frames.waiting.size).toBe(1);
  player.toggle();

  expect(player.getState().playing).toBe(false);
  expect(frames.waiting.size).toBe(0);
});

test("seeking is limited to the result and keeps playing or paused", async () => {
  const { player, frames } = await playback();

  player.seek(30);
  expect(player.getState()).toMatchObject({ t_s: 30, playing: false });
  player.seek(500);
  expect(time(player)).toBe(66);
  player.seek(-1);
  expect(time(player)).toBe(0);

  player.play();
  frames.frame(0);
  player.seek(10);
  frames.frame(100);
  expect(time(player)).toBeCloseTo(10.1, 9);
});

test("the end stops the frames, and play starts again from the beginning", async () => {
  const { player, frames } = await playback(0.05);
  player.play();
  frames.frame(0);

  frames.frame(100);
  expect(player.getState()).toMatchObject({ t_s: 0.05, playing: false });
  expect(frames.waiting.size).toBe(0);

  player.play();
  expect(player.getState()).toMatchObject({ t_s: 0, playing: true });
});

test("there is nothing to play before something is loaded", async () => {
  const { player, frames } = await playback(0);

  player.play();

  expect(player.getState().playing).toBe(false);
  expect(frames.waiting.size).toBe(0);
});

test("listeners hear every change until the player is disposed", async () => {
  const { player, frames } = await playback();
  const listener = vi.fn();
  player.subscribe(listener);

  player.play();
  frames.frame(0);
  frames.frame(100);
  expect(listener).toHaveBeenCalled();

  listener.mockClear();
  player.dispose();
  frames.frame(200);
  expect(frames.waiting.size).toBe(0);
  expect(listener).not.toHaveBeenCalled();
});
