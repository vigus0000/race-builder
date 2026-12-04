/** Line charts against distance, as drawing commands. */
import type { Command, Point } from "./commands";
import { clamp, indexAtOrBefore, interpolate } from "./series";
import type { Theme } from "./theme";

const LEFT = 44;
const RIGHT_PAD = 10;
const TOP = 8;
const BOTTOM_PAD = 20;

export interface Series {
  label: string;
  color: string;
  s_m: number[];
  values: number[];
}

export interface ChartInput {
  series: Series[];
  width: number;
  height: number;
  /** The distance at the right edge. */
  length_m: number;
  theme: Theme;
  /** Values that hold until the next sample, like gears. */
  step?: boolean;
  highlight?: { start_s_m: number; end_s_m: number } | null;
  cursors?: { s_m: number; color: string }[];
}

/** Round numbers that reach from at or below min to at or above max. */
export function niceTicks(min: number, max: number, count = 4, whole = false): number[] {
  const rough = (max - min) / count;
  const magnitude = 10 ** Math.floor(Math.log10(rough));
  const factor = [1, 2, 5, 10].find((f) => rough / magnitude <= f) ?? 10;
  const step = whole ? Math.max(1, factor * magnitude) : factor * magnitude;
  const ticks: number[] = [];
  const last = Math.ceil(max / step - 1e-9);
  for (let i = Math.floor(min / step + 1e-9); i <= last; i++) {
    ticks.push(Number((i * step).toFixed(10)));
  }
  return ticks;
}

export function chartLayout(input: ChartInput) {
  const { series, width, height, length_m, step } = input;
  const left = LEFT;
  const right = width - RIGHT_PAD;
  const top = TOP;
  const bottom = height - BOTTOM_PAD;
  const values = series.flatMap((s) => s.values);
  let min = values.reduce((a, b) => Math.min(a, b), Infinity);
  let max = values.reduce((a, b) => Math.max(a, b), -Infinity);
  if (min === max) {
    min -= 1;
    max += 1;
  }
  const yTicks = niceTicks(min, max, 4, step);
  const low = yTicks[0];
  const high = yTicks[yTicks.length - 1];
  return {
    left,
    right,
    top,
    bottom,
    yTicks,
    xTicks: niceTicks(0, length_m, 5).filter((s) => s <= length_m),
    x: (s_m: number) => left + (s_m / length_m) * (right - left),
    y: (value: number) => bottom - ((value - low) / (high - low)) * (bottom - top),
    distanceAt: (px: number) => clamp(((px - left) / (right - left)) * length_m, 0, length_m),
  };
}

export function valueAt(series: Series, s_m: number, step: boolean): number {
  if (step) return series.values[indexAtOrBefore(series.s_m, s_m)];
  return interpolate(series.s_m, series.values, s_m);
}

export function chartScene(input: ChartInput): Command[] {
  const { series, theme, step, highlight, cursors = [] } = input;
  const layout = chartLayout(input);
  const { left, right, top, bottom, x, y } = layout;
  const commands: Command[] = [];

  if (highlight) {
    commands.push({
      kind: "rect",
      role: "highlight",
      x: x(highlight.start_s_m),
      y: top,
      w: x(highlight.end_s_m) - x(highlight.start_s_m),
      h: bottom - top,
      fill: theme.text,
      alpha: 0.1,
    });
  }

  for (const tick of layout.yTicks) {
    commands.push(
      {
        kind: "path",
        role: "grid",
        points: [
          [left, y(tick)],
          [right, y(tick)],
        ],
        stroke: theme.grid,
        width: 1,
      },
      {
        kind: "text",
        role: "tick",
        x: left - 6,
        y: y(tick),
        text: String(tick),
        fill: theme.textSecondary,
        align: "right",
        baseline: "middle",
      },
    );
  }
  for (const tick of layout.xTicks) {
    const at = x(tick);
    commands.push({
      kind: "text",
      role: "tick",
      x: at,
      y: bottom + 6,
      text: `${tick} m`,
      fill: theme.textSecondary,
      align: at > right - 24 ? "right" : "center",
      baseline: "top",
    });
  }

  for (const one of series) {
    const points: Point[] = [];
    one.s_m.forEach((s_m, i) => {
      if (step && i > 0) points.push([x(s_m), y(one.values[i - 1])]);
      points.push([x(s_m), y(one.values[i])]);
    });
    commands.push({ kind: "path", role: "series", points, stroke: one.color, width: 2 });
  }

  for (const cursor of cursors) {
    commands.push({
      kind: "path",
      role: "cursor",
      points: [
        [x(cursor.s_m), top],
        [x(cursor.s_m), bottom],
      ],
      stroke: cursor.color,
      width: 1,
    });
  }
  return commands;
}
