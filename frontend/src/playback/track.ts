/** From distance along a track to its position seen from above (contract 4). */
import type { Track } from "../api/types";
import { clamp } from "./series";

/** A closed track has one segment after its last sample, back to the first. */
export function trackLength(track: Track): number {
  return (track.x_m.length - (track.closed ? 0 : 1)) * track.ds_m;
}

export function positionAt(track: Track, s_m: number): { x_m: number; y_m: number } {
  const n = track.x_m.length;
  const samples = s_m / track.ds_m;
  const at = track.closed ? ((samples % n) + n) % n : clamp(samples, 0, n - 1);
  const i = Math.min(Math.floor(at), n - 1);
  const j = track.closed ? (i + 1) % n : Math.min(i + 1, n - 1);
  const share = at - i;
  return {
    x_m: track.x_m[i] + (track.x_m[j] - track.x_m[i]) * share,
    y_m: track.y_m[i] + (track.y_m[j] - track.y_m[i]) * share,
  };
}
