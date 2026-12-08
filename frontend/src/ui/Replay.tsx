/** The replay of a lap: the track from above, its controls, readouts and charts.
 * Everything shown is read from the results; nothing is computed again.
 */
import { useEffect, useMemo, useState } from "preact/hooks";

import { createApi } from "../api/client";
import type { LapResult } from "../api/types";
import { buildable, type State } from "../designer/store";
import { largestDifference, WINDOW_M } from "../playback/compare";
import { DRIVE_STATES, WARNING_LABELS } from "../playback/labels";
import { createPlayback, type Playback } from "../playback/player";
import { createRecords } from "../playback/records";
import { createReplay, type ReplayState, sameDesign } from "../playback/replay";
import { type SceneInput, trackScene } from "../playback/scene";
import { type Moment, stateAt } from "../playback/stateAt";
import type { Theme } from "../playback/theme";
import { trackLength } from "../playback/track";
import { Charts } from "./Charts";
import { Drawing, useTheme, useWidth } from "./Drawing";
import { RecordList, SaveButton } from "./Records";
import { FailureNote } from "./Sidebar";
import { useStore } from "./useStore";
import "./replay.css";

const MAP_HEIGHT = 420;

function createControllers() {
  const replay = createReplay({ api: createApi() });
  const player = createPlayback({
    requestFrame: (callback) => requestAnimationFrame(callback),
    cancelFrame: (handle) => cancelAnimationFrame(handle),
  });
  let loaded: LapResult | null = null;
  replay.subscribe(() => {
    const { car, ghost, others } = replay.getState();
    if (car === loaded) return;
    loaded = car;
    const laps = [car, ghost, ...others.map((o) => o.lap)];
    player.load(car ? Math.max(...laps.map((lap) => lap?.lap_time_s ?? 0)) : 0);
  });
  const records = createRecords({ storage: localStorage, now: () => new Date().toISOString() });
  return { replay, player, records };
}

type Player = ReturnType<typeof createPlayback>;

interface ControlsProps {
  clock: Playback;
  player: Player;
  follow: boolean;
  onFollow: () => void;
}

function Controls({ clock, player, follow, onFollow }: ControlsProps) {
  return (
    <div class="controls">
      <button class="play" onClick={player.toggle}>
        {clock.playing ? "暫停" : "播放"}
      </button>
      <button aria-pressed={follow} onClick={onFollow}>
        跟車
      </button>
      <input
        type="range"
        aria-label="時間軸"
        min={0}
        max={clock.duration_s}
        step="any"
        value={clock.t_s}
        onInput={(e) => player.seek(Number((e.target as HTMLInputElement).value))}
      />
      <span class="time" data-testid="replay-time">
        {clock.t_s.toFixed(2)} s / {clock.duration_s.toFixed(2)} s
      </span>
    </div>
  );
}

interface LegendProps {
  ghostLabel: string | null;
  others: string[];
  theme: Theme;
}

function Legend({ ghostLabel, others, theme }: LegendProps) {
  return (
    <ul class="legend" data-testid="replay-legend">
      <li>
        <span class="line-key" style={{ background: theme.car }} />
        本車
      </li>
      {ghostLabel && (
        <li>
          <span class="ring-key" style={{ borderColor: theme.ghost }} />
          幽靈車{others.length > 0 ? " 1" : ""}（{ghostLabel}）
        </li>
      )}
      {others.map((label, i) => (
        <li key={label + i}>
          <span class="ring-key" style={{ borderColor: theme.others[i] }} />
          幽靈車 {i + 2}（{label}）
        </li>
      ))}
      {DRIVE_STATES.map((name, state) => (
        <li key={name}>
          <span class="dot-key" style={{ background: theme.states[state] }} />
          {name}
        </li>
      ))}
    </ul>
  );
}

interface ReadoutProps {
  testId: string;
  title: string;
  color: string;
  moment: Moment;
}

function Readout({ testId, title, color, moment }: ReadoutProps) {
  const rows: [string, string][] = [
    ["速度", `${moment.v_mps.toFixed(1)} m/s`],
    ["檔位", moment.gear === 0 ? "空檔" : `${moment.gear} 檔`],
    ["狀態", DRIVE_STATES[moment.drive_state]],
    ["油門", `${Math.round(moment.throttle * 100)}%`],
    ["煞車踏板", `${Math.round(moment.brake * 100)}%`],
    ["距離", `${Math.round(moment.s_m)} m`],
    ["前胎", `${moment.tire_temp_front_C.toFixed(0)} °C`],
    ["後胎", `${moment.tire_temp_rear_C.toFixed(0)} °C`],
    ["引擎", `${moment.engine_temp_C.toFixed(0)} °C`],
    ["煞車碟", `${moment.brake_temp_C.toFixed(0)} °C`],
  ];
  return (
    <div class="readout" data-testid={testId}>
      <h3>
        <span class="line-key" style={{ background: color }} />
        {title}
      </h3>
      <dl>
        {rows.map(([name, value]) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

const kilometres = (metres: number | null) => (metres === null ? undefined : metres / 1000);

const SUMMARY: [string, number, (lap: LapResult) => number | undefined][] = [
  ["圈速（s）", 3, (lap) => lap.lap_time_s],
  ["分段 1（s）", 3, (lap) => lap.sector_times_s[0]],
  ["分段 2（s）", 3, (lap) => lap.sector_times_s[1]],
  ["分段 3（s）", 3, (lap) => lap.sector_times_s[2]],
  ["最高速（m/s）", 1, (lap) => lap.v_max_mps],
  ["最低速（m/s）", 1, (lap) => lap.v_min_mps],
  ["最大側向 G（g）", 2, (lap) => lap.ay_max_g],
  ["最高胎溫（°C）", 1, (lap) => lap.tire_temp_max_C],
  ["最高引擎溫度（°C）", 1, (lap) => lap.engine_temp_max_C],
  ["可靠度", 3, (lap) => lap.reliability_index],
  ["引擎熱", 3, (lap) => lap.reliability_parts.engine_thermal],
  ["引擎機械", 3, (lap) => lap.reliability_parts.engine_mechanical],
  ["前胎耐久", 3, (lap) => lap.reliability_parts.tyre_front],
  ["後胎耐久", 3, (lap) => lap.reliability_parts.tyre_rear],
  ["本圈受損程度", 3, (lap) => lap.retirement_risk],
  ["前胎壽（km）", 0, (lap) => kilometres(lap.tyre_life_front_m)],
  ["後胎壽（km）", 0, (lap) => kilometres(lap.tyre_life_rear_m)],
  ["停站次數", 0, (lap) => lap.pit_stops],
];

function Summary({ car, ghost }: { car: LapResult; ghost: LapResult | null }) {
  return (
    <table class="summary" data-testid="lap-summary">
      <thead>
        <tr>
          <th>整圈</th>
          <th>本車</th>
          {ghost && <th>幽靈車</th>}
          {ghost && <th>本車 − 幽靈車</th>}
        </tr>
      </thead>
      <tbody>
        {SUMMARY.map(([name, digits, read]) => {
          const mine = read(car);
          if (mine === undefined) return null;
          const theirs = ghost ? read(ghost) : undefined;
          const delta = theirs === undefined ? null : mine - theirs;
          return (
            <tr key={name}>
              <td>{name}</td>
              <td>{mine.toFixed(digits)}</td>
              {ghost && <td>{theirs?.toFixed(digits) ?? "—"}</td>}
              {ghost && (
                <td>{delta === null ? "—" : `${delta > 0 ? "+" : ""}${delta.toFixed(digits)}`}</td>
              )}
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function Warnings({ lap }: { lap: LapResult }) {
  if (lap.warnings.length === 0) return null;
  return (
    <ul class="warnings">
      {lap.warnings.map((warning) => (
        <li key={warning.code} data-severity={warning.severity}>
          {warning.severity === "info" ? "ℹ" : "⚠"} {WARNING_LABELS[warning.code]}
          {warning.at_s_m === null ? "" : `（${Math.round(warning.at_s_m)} m 起）`}
        </li>
      ))}
    </ul>
  );
}

/** A component of its own, so that its width is measured once it is on the page. */
function TrackMap(props: Omit<SceneInput, "width" | "height">) {
  const [ref, width] = useWidth(640);
  return (
    <div class="map" ref={ref}>
      <Drawing
        label="俯視賽道"
        width={width}
        height={MAP_HEIGHT}
        commands={trackScene({ ...props, width, height: MAP_HEIGHT })}
      />
    </div>
  );
}

interface ViewProps {
  shown: ReplayState;
  clock: Playback;
  player: Player;
}

function View({ shown, clock, player }: ViewProps) {
  const { track, car, ghost, ghostLabel, others } = shown;
  const theme = useTheme();
  const [follow, setFollow] = useState(false);
  const difference = useMemo(() => (car && ghost ? largestDifference(car, ghost) : null), [
    car,
    ghost,
  ]);
  if (!track || !car) return null;

  const now = stateAt(car, clock.t_s);
  const ghostNow = ghost ? stateAt(ghost, clock.t_s) : null;
  const cursors = [{ s_m: now.s_m, color: theme.car }];
  if (ghostNow) cursors.unshift({ s_m: ghostNow.s_m, color: theme.ghost });

  return (
    <>
      <Controls
        clock={clock}
        player={player}
        follow={follow}
        onFollow={() => setFollow(!follow)}
      />
      <Legend
        ghostLabel={ghost ? ghostLabel : null}
        others={others.map((o) => o.label)}
        theme={theme}
      />
      <div class="stage">
        <TrackMap
          track={track}
          t_s={clock.t_s}
          car={car}
          ghost={ghost}
          others={others.map((o, i) => ({ car: o.lap, color: theme.others[i], number: i + 2 }))}
          follow={follow}
          theme={theme}
        />
        <div class="readouts">
          <Readout testId="readout-car" title="本車" color={theme.car} moment={now} />
          {ghostNow && (
            <Readout testId="readout-ghost" title="幽靈車" color={theme.ghost} moment={ghostNow} />
          )}
        </div>
      </div>
      {ghost && (
        <p data-testid="largest-difference">
          {difference
            ? `時間差最大的路段（圖表中的陰影，比較長度 ${WINDOW_M} m）：` +
              `${Math.round(difference.start_s_m)}–${Math.round(difference.end_s_m)} m，` +
              `本車${difference.time_s < 0 ? "快" : "慢"} ${Math.abs(difference.time_s).toFixed(3)} s`
            : "兩車沒有哪一段的通過時間不同"}
        </p>
      )}
      <Charts
        car={car}
        ghost={ghost}
        theme={theme}
        length_m={trackLength(track)}
        highlight={difference}
        cursors={cursors}
      />
      <Summary car={car} ghost={ghost} />
      <Warnings lap={car} />
    </>
  );
}

export function Replay({ state }: { state: State }) {
  const [{ replay, player, records }] = useState(createControllers);
  const shown = useStore(replay);
  const clock = useStore(player);
  const saved = useStore(records);

  useEffect(
    () => () => {
      replay.dispose();
      player.dispose();
    },
    [],
  );

  const allowed = buildable(state.quote);
  const track = state.tracks.find((t) => t.slug === state.trackSlug);
  const outdated =
    shown.spec && state.car && !sameDesign(shown.spec, state.car)
      ? "設計"
      : shown.track && shown.track.slug !== state.trackSlug
        ? "預估賽道"
        : null;

  function run() {
    const { car, playerId, carId, trackSlug } = state;
    const ghosts = saved.records
      .filter((r) => r.ghost && r.track_slug === trackSlug)
      .map((r) => ({ label: r.name, spec: r.spec }));
    if (car) replay.run({ spec: car, playerId, carId, trackSlug, ghosts });
  }

  return (
    <section class="panel replay">
      <h2>單圈回放</h2>
      <div class="controls">
        <button disabled={!allowed || shown.status === "loading"} onClick={run}>
          跑單圈
        </button>
        <SaveButton shown={shown} records={records} saved={saved} />
        <span>賽道：{track?.name ?? state.trackSlug}（同預估賽道）</span>
        {!allowed && <span class="invalid">超出預算或零件目錄的車不能跑單圈</span>}
      </div>
      {shown.status === "loading" && <p>模擬中…（受損的車可能要數十秒）</p>}
      {shown.error && <FailureNote failure={shown.error} />}
      {shown.status === "ready" && outdated && (
        <p class="invalid">{outdated}已改動，畫面是改動前的回放。按「跑單圈」更新。</p>
      )}
      {shown.ghostNote && <p>{shown.ghostNote}</p>}
      <RecordList state={state} records={records} saved={saved} current={shown.car} />
      <View shown={shown} clock={clock} player={player} />
    </section>
  );
}
