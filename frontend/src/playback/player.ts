/** The playback clock. It only moves time; drawing listens to it. */
import { clamp } from "./series";

export const RATES = [5, 20, 60] as const;

/** So that a tab coming back from the background does not leap ahead. */
const MAX_STEP_S = 0.25;

export interface Playback {
  t_s: number;
  duration_s: number;
  rate: number;
  playing: boolean;
}

/** The clock after elapsed_s of real time. */
export function advance(state: Playback, elapsed_s: number): Playback {
  if (!state.playing) return state;
  const t_s = state.t_s + elapsed_s * state.rate;
  if (t_s < state.duration_s) return { ...state, t_s };
  return { ...state, t_s: state.duration_s, playing: false };
}

export interface FrameSource {
  requestFrame(callback: (time_ms: number) => void): number;
  cancelFrame(handle: number): void;
}

export function createPlayback({ requestFrame, cancelFrame }: FrameSource) {
  let state: Playback = { t_s: 0, duration_s: 0, rate: RATES[0], playing: false };
  let handle: number | null = null;
  /** The time of the previous frame; null before the first one after play. */
  let previous_ms: number | null = null;
  const listeners = new Set<() => void>();

  function set(next: Playback): void {
    if (next === state) return;
    state = next;
    listeners.forEach((listener) => listener());
  }

  function stop(): void {
    if (handle !== null) cancelFrame(handle);
    handle = null;
    previous_ms = null;
  }

  function schedule(): void {
    handle ??= requestFrame(tick);
  }

  function tick(time_ms: number): void {
    handle = null;
    if (!state.playing) return;
    const elapsed = previous_ms === null ? 0 : (time_ms - previous_ms) / 1000;
    previous_ms = time_ms;
    const next = elapsed > 0 ? advance(state, Math.min(elapsed, MAX_STEP_S)) : state;
    if (next.playing) schedule();
    else previous_ms = null;
    set(next);
  }

  function play(): void {
    if (state.playing || state.duration_s <= 0) return;
    const t_s = state.t_s < state.duration_s ? state.t_s : 0;
    set({ ...state, t_s, playing: true });
    schedule();
  }

  function pause(): void {
    stop();
    if (state.playing) set({ ...state, playing: false });
  }

  return {
    getState: () => state,
    subscribe(listener: () => void): () => void {
      listeners.add(listener);
      return () => void listeners.delete(listener);
    },
    /** Waits at the start of something duration_s long; the rate is kept. */
    load(duration_s: number): void {
      stop();
      set({ ...state, t_s: 0, duration_s, playing: false });
    },
    play,
    pause,
    toggle(): void {
      if (state.playing) pause();
      else play();
    },
    seek(t_s: number): void {
      set({ ...state, t_s: clamp(t_s, 0, state.duration_s) });
    },
    setRate(rate: number): void {
      set({ ...state, rate });
    },
    dispose(): void {
      stop();
      listeners.clear();
    },
  };
}
