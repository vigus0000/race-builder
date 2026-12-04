/** Speed, gear and temperature against distance, with both cars on each. */
import type { ComponentChildren } from "preact";
import { useState } from "preact/hooks";

import type { LapResult, TimeSeries } from "../api/types";
import { chartLayout, chartScene, type Series, valueAt } from "../playback/chart";
import type { Difference } from "../playback/compare";
import { type TemperatureKey, TEMPERATURES } from "../playback/labels";
import type { Theme } from "../playback/theme";
import { Drawing, useWidth } from "./Drawing";

const HEIGHT = 170;
/** How far an arrow key moves the crosshair, as a share of the lap. */
const KEY_STEP = 1 / 100;

interface Cars {
  car: LapResult;
  ghost: LapResult | null;
  theme: Theme;
}

function seriesOf({ car, ghost, theme }: Cars, key: keyof TimeSeries): Series[] {
  const one = (label: string, color: string, result: LapResult) => ({
    label,
    color,
    s_m: result.samples.s_m,
    values: result.samples[key],
  });
  const series = [one("本車", theme.car, car)];
  // The ghost first, so that the line of the design lies on top of it.
  if (ghost) series.unshift(one("幽靈車", theme.ghost, ghost));
  return series;
}

interface ChartProps extends Cars {
  label: string;
  title: ComponentChildren;
  field: keyof TimeSeries;
  digits: number;
  step?: boolean;
  length_m: number;
  highlight: Difference | null;
  cursors: { s_m: number; color: string }[];
  hover: number | null;
  onHover: (s_m: number | null) => void;
}

function Chart(props: ChartProps) {
  const { label, title, field, digits, step, length_m, theme, highlight, hover, onHover } = props;
  const [ref, width] = useWidth(640);
  const [active, setActive] = useState(false);
  const series = seriesOf(props, field);
  const input = {
    series,
    width,
    height: HEIGHT,
    length_m,
    theme,
    step,
    highlight,
    cursors:
      hover === null ? props.cursors : [...props.cursors, { s_m: hover, color: theme.text }],
  };
  const layout = chartLayout(input);

  const show = (s_m: number | null) => {
    setActive(s_m !== null);
    onHover(s_m);
  };

  function point(event: PointerEvent) {
    const box = (event.currentTarget as HTMLCanvasElement).getBoundingClientRect();
    show(layout.distanceAt(((event.clientX - box.left) / box.width) * width));
  }

  function key(event: KeyboardEvent) {
    const move = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (event.key === "Escape") show(null);
    if (move === undefined) return;
    event.preventDefault();
    const from = hover ?? props.cursors[0]?.s_m ?? 0;
    show(Math.min(length_m, Math.max(0, from + move * KEY_STEP * length_m)));
  }

  return (
    <figure class="chart">
      <figcaption>{title}</figcaption>
      <div class="plot" ref={ref}>
        <Drawing
          label={label}
          width={width}
          height={HEIGHT}
          commands={chartScene(input)}
          tabIndex={0}
          onPointerMove={point}
          onPointerLeave={() => show(null)}
          onKeyDown={key}
          onBlur={() => show(null)}
        />
        {active && hover !== null && (
          <div
            class="tooltip"
            style={
              layout.x(hover) < width / 2
                ? { left: `${(layout.x(hover) / width) * 100}%`, marginLeft: "0.5rem" }
                : { right: `${(1 - layout.x(hover) / width) * 100}%`, marginRight: "0.5rem" }
            }
          >
            <div>{Math.round(hover)} m</div>
            {[...series].reverse().map((one) => (
              <div key={one.label}>
                <span class="line-key" style={{ background: one.color }} />
                <strong>{valueAt(one, hover, step ?? false).toFixed(digits)}</strong> {one.label}
              </div>
            ))}
          </div>
        )}
      </div>
    </figure>
  );
}

type Props = Cars & {
  length_m: number;
  highlight: Difference | null;
  cursors: { s_m: number; color: string }[];
};

export function Charts(props: Props) {
  const [temperature, setTemperature] = useState<TemperatureKey>(TEMPERATURES[0].key);
  const [hover, setHover] = useState<number | null>(null);
  const shared = { ...props, hover, onHover: setHover };
  return (
    <div class="charts">
      <Chart {...shared} label="速度對距離" title="速度（m/s）" field="v_mps" digits={1} />
      <Chart {...shared} label="檔位對距離" title="檔位" field="gear" digits={0} step />
      <Chart
        {...shared}
        label="溫度對距離"
        field={temperature}
        digits={1}
        title={
          <label class="inline">
            溫度（°C）
            <select
              aria-label="溫度項目"
              value={temperature}
              onChange={(e) => setTemperature((e.target as HTMLSelectElement).value as TemperatureKey)}
            >
              {TEMPERATURES.map((t) => (
                <option key={t.key} value={t.key}>
                  {t.label}
                </option>
              ))}
            </select>
          </label>
        }
      />
    </div>
  );
}
