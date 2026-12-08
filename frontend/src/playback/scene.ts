/** The track seen from above with the cars on it, as drawing commands. */
import type { Track } from "../api/types";
import type { Command, Point } from "./commands";
import { DRIVE_STATES } from "./labels";
import { indexAtOrBefore, interpolate } from "./series";
import { type SampledResult, stateAt } from "./stateAt";
import type { Theme } from "./theme";
import { positionAt, trackLength } from "./track";

/** How much of the recent past a car leaves behind it, in simulated time. */
export const TRAIL_S = 3;

/** How many metres across the view is while the camera follows the car. */
export const FOLLOW_SPAN_M = 200;

const PADDING = 24;
const TRACK_WIDTH = 10;
/** The road when following: a drawn width, since the track data holds none. */
const FOLLOW_TRACK_M = 12;
/** Lines across the road when following: on a straight nothing else moves. */
const MARK_EVERY_M = 50;
const START_HALF_PX = 9;
const CAR_RADIUS = 7;
const GHOST_RADIUS = 9;

type Project = (x_m: number, y_m: number) => Point;

/** The whole track in the view, in the middle, shape kept, y pointing up. */
export function fitTrack(track: Track, width: number, height: number, padding: number): Project {
  const minX = Math.min(...track.x_m);
  const minY = Math.min(...track.y_m);
  const spanX = Math.max(...track.x_m) - minX || 1;
  const spanY = Math.max(...track.y_m) - minY || 1;
  const scale = Math.min((width - 2 * padding) / spanX, (height - 2 * padding) / spanY);
  const left = (width - spanX * scale) / 2;
  const bottom = (height - spanY * scale) / 2;
  return (x_m, y_m) => [left + (x_m - minX) * scale, height - bottom - (y_m - minY) * scale];
}

interface Run {
  state: number;
  points: Point[];
}

function marks(track: Track, project: Project, half: number, stroke: string): Command[] {
  const out: Command[] = [];
  for (let s_m = MARK_EVERY_M; s_m < trackLength(track); s_m += MARK_EVERY_M) {
    const here = positionAt(track, s_m);
    const next = positionAt(track, s_m + 1);
    const [x, y] = project(here.x_m, here.y_m);
    const [x1, y1] = project(next.x_m, next.y_m);
    const length = Math.hypot(x1 - x, y1 - y) || 1;
    const dx = (-(y1 - y) / length) * half;
    const dy = ((x1 - x) / length) * half;
    out.push({
      kind: "path",
      role: "mark",
      points: [
        [x - dx, y - dy],
        [x + dx, y + dy],
      ],
      stroke,
      width: 2,
    });
  }
  return out;
}

/** The last TRAIL_S of a car up to t_s, one run per stretch in the same state. */
function trail(result: SampledResult, t_s: number, place: (s_m: number) => Point): Run[] {
  const { t_s: times, s_m, drive_state } = result.samples;
  const from = Math.max(times[0], t_s - TRAIL_S);
  const to = Math.min(times[times.length - 1], t_s);
  const runs: Run[] = [];
  for (let i = indexAtOrBefore(times, from); i + 1 < times.length && times[i] < to; i++) {
    const start = Math.max(from, times[i]);
    const end = Math.min(to, times[i + 1]);
    if (end <= start) continue;
    let run = runs[runs.length - 1];
    if (!run || run.state !== drive_state[i]) {
      run = { state: drive_state[i], points: [place(interpolate(times, s_m, start))] };
      runs.push(run);
    }
    run.points.push(place(interpolate(times, s_m, end)));
  }
  return runs;
}

export interface SceneInput {
  track: Track;
  width: number;
  height: number;
  padding?: number;
  t_s: number;
  car: SampledResult;
  ghost?: SampledResult | null;
  /** More ghosts. With any, every ghost carries its number. */
  others?: { car: SampledResult; color: string; number: number }[];
  /** Keep the car in the middle and show FOLLOW_SPAN_M across. */
  follow?: boolean;
  theme: Theme;
}

/** The surroundings of a point, that point in the middle, y pointing up. */
function around(x_m: number, y_m: number, width: number, height: number): Project {
  const scale = width / FOLLOW_SPAN_M;
  return (x, y) => [width / 2 + (x - x_m) * scale, height / 2 - (y - y_m) * scale];
}

/** Below its ring, clear of the car's own label above. Each number has its own
 * place side by side, so that ghosts running together can still be counted.
 */
function ghostNumber(x: number, y: number, number: number, theme: Theme): Command {
  return {
    kind: "text",
    role: "ghost-number",
    x: x + (number - 2) * 9,
    y: y + GHOST_RADIUS + 2,
    text: String(number),
    fill: theme.text,
    align: "center",
    baseline: "top",
  };
}

export function trackScene(input: SceneInput): Command[] {
  const { track, width, height, padding = PADDING, t_s, car, ghost, follow, theme } = input;
  const { others = [] } = input;
  const moment = stateAt(car, t_s);
  const centre = positionAt(track, moment.s_m);
  const project = follow
    ? around(centre.x_m, centre.y_m, width, height)
    : fitTrack(track, width, height, padding);
  const place = (s_m: number): Point => {
    const { x_m, y_m } = positionAt(track, s_m);
    return project(x_m, y_m);
  };
  const road = follow ? (FOLLOW_TRACK_M * width) / FOLLOW_SPAN_M : TRACK_WIDTH;
  const startHalf = follow ? road * 0.9 : START_HALF_PX;

  const outline = track.x_m.map((x, i) => project(x, track.y_m[i]));
  const [first, second] = outline;
  const length = Math.hypot(second[0] - first[0], second[1] - first[1]) || 1;
  const across: Point = [
    (-(second[1] - first[1]) / length) * startHalf,
    ((second[0] - first[0]) / length) * startHalf,
  ];
  const commands: Command[] = [
    {
      kind: "path",
      role: "track",
      points: outline,
      closed: track.closed,
      stroke: theme.track,
      width: road,
    },
    {
      kind: "path",
      role: "start",
      points: [
        [first[0] - across[0], first[1] - across[1]],
        [first[0] + across[0], first[1] + across[1]],
      ],
      stroke: theme.text,
      width: 2,
    },
  ];

  if (follow) commands.push(...marks(track, project, road / 2, theme.surface));

  if (ghost) {
    const points = trail(ghost, t_s, place).flatMap((run, i) =>
      i === 0 ? run.points : run.points.slice(1),
    );
    if (points.length > 0) {
      commands.push({
        kind: "path",
        role: "ghost-trail",
        points,
        stroke: theme.ghost,
        width: 2,
        alpha: 0.6,
      });
    }
    const [x, y] = place(stateAt(ghost, t_s).s_m);
    commands.push({
      kind: "circle",
      role: "ghost",
      x,
      y,
      r: GHOST_RADIUS,
      fill: null,
      stroke: theme.ghost,
      width: 2.5,
    });
    if (others.length > 0) commands.push(ghostNumber(x, y, 1, theme));
  }

  for (const other of others) {
    const [x, y] = place(stateAt(other.car, t_s).s_m);
    commands.push(
      {
        kind: "circle",
        role: "other-ghost",
        x,
        y,
        r: GHOST_RADIUS,
        fill: null,
        stroke: other.color,
        width: 2.5,
      },
      ghostNumber(x, y, other.number, theme),
    );
  }

  for (const run of trail(car, t_s, place)) {
    commands.push({
      kind: "path",
      role: "trail",
      points: run.points,
      stroke: theme.states[run.state],
      width: 4,
    });
  }
  // Following, the car is the middle itself, not a rounding away from it.
  const [x, y] = follow ? [width / 2, height / 2] : place(moment.s_m);
  commands.push(
    {
      kind: "circle",
      role: "car",
      x,
      y,
      r: CAR_RADIUS,
      fill: theme.states[moment.drive_state],
      stroke: theme.surface,
      width: 2,
    },
    {
      // The state in words: red and green alone do not tell every reader apart.
      kind: "text",
      role: "car-label",
      x: x + (x < width - 48 ? 11 : -11),
      y: y - 9,
      text: DRIVE_STATES[moment.drive_state],
      fill: theme.text,
      align: x < width - 48 ? "left" : "right",
      baseline: "bottom",
    },
  );
  return commands;
}
