/** Saving a lap, and the saved laps of the track side by side. */
import type { LapResult } from "../api/types";
import type { State } from "../designer/store";
import { specDiff } from "../playback/diff";
import { MAX_GHOSTS, type Records, type RecordsState, type RunRecord } from "../playback/records";
import type { ReplayState } from "../playback/replay";

interface SaveProps {
  shown: ReplayState;
  records: Records;
  saved: RecordsState;
}

export function SaveButton({ shown, records, saved }: SaveProps) {
  const { car, spec, status } = shown;
  if (status !== "ready" || !car || !spec) return null;
  // The same design on the same track and model gives the same lap.
  const done = saved.records.some(
    (r) =>
      r.spec_hash === car.spec_hash &&
      r.track_slug === car.track_slug &&
      r.model_version === car.model_version,
  );
  return (
    <button disabled={done} onClick={() => records.add(car, spec)}>
      {done ? "已儲存" : "儲存這次紀錄"}
    </button>
  );
}

const signed = (value: number, digits: number) => {
  const text = value.toFixed(digits);
  return Number(text) > 0 ? `+${text}` : text;
};

/** Numbers that do not fit a column: name, digits, how to read them. */
const MORE: [string, number, (r: RunRecord | LapResult) => number | null | undefined][] = [
  ["分段 1（s）", 3, (r) => r.sector_times_s[0]],
  ["分段 2（s）", 3, (r) => r.sector_times_s[1]],
  ["分段 3（s）", 3, (r) => r.sector_times_s[2]],
  ["最低速（m/s）", 1, (r) => r.v_min_mps],
  ["最大側向 G（g）", 2, (r) => r.ay_max_g],
  ["最高胎溫（°C）", 1, (r) => r.tire_temp_max_C],
  ["最高引擎溫度（°C）", 1, (r) => r.engine_temp_max_C],
  ["前胎壽（km）", 0, (r) => (r.tyre_life_front_m ?? NaN) / 1000],
  ["後胎壽（km）", 0, (r) => (r.tyre_life_rear_m ?? NaN) / 1000],
];

const when = (iso: string) =>
  new Date(iso).toLocaleString("zh-TW", {
    month: "numeric",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });

interface RowProps {
  record: RunRecord;
  records: Records;
  state: State;
  current: LapResult | null;
  full: boolean;
}

function Row({ record, records, state, current, full }: RowProps) {
  const differences = state.car ? specDiff(record.spec, state.car) : [];
  return (
    <tbody>
      <tr>
        <td>
          <input
            type="checkbox"
            aria-label={`${record.name} 當幽靈車`}
            checked={record.ghost}
            disabled={!record.ghost && full}
            onChange={() => records.toggleGhost(record.id)}
          />
        </td>
        <td class="name">
          <input
            aria-label="紀錄名稱"
            value={record.name}
            onChange={(e) => records.rename(record.id, (e.target as HTMLInputElement).value)}
          />
          <small>{when(record.saved_at)}</small>
          {current && current.model_version !== record.model_version && (
            <small class="invalid">舊版模型的數字，不能直接比較</small>
          )}
        </td>
        <td>{record.lap_time_s.toFixed(3)}</td>
        <td>{current ? signed(record.lap_time_s - current.lap_time_s, 3) : "—"}</td>
        <td>{record.v_max_mps.toFixed(1)}</td>
        <td>{record.reliability_index.toFixed(3)}</td>
        <td>{record.pit_stops}</td>
        <td>
          <button aria-label={`刪除 ${record.name}`} onClick={() => records.remove(record.id)}>
            刪除
          </button>
        </td>
      </tr>
      <tr class="more">
        <td />
        <td colSpan={7}>
          <details>
            <summary>
              {differences.length === 0
                ? "設定和畫面上的設計相同"
                : `有 ${differences.length} 項設定和畫面上不同`}
              ，點開看細節
            </summary>
            {differences.length > 0 && (
              <ul>
                {differences.map((d) => (
                  <li key={d.path}>
                    {d.label}：{d.from}（目前 {d.to}）
                  </li>
                ))}
              </ul>
            )}
            <dl>
              {MORE.map(([name, digits, read]) => {
                const value = read(record);
                if (value === undefined || value === null || Number.isNaN(value)) return null;
                const now = current ? read(current) : undefined;
                return (
                  <div key={name}>
                    <dt>{name}</dt>
                    <dd>
                      {value.toFixed(digits)}
                      {typeof now === "number" && !Number.isNaN(now) && (
                        <small> 本次 {now.toFixed(digits)}</small>
                      )}
                    </dd>
                  </div>
                );
              })}
            </dl>
          </details>
        </td>
      </tr>
    </tbody>
  );
}

interface ListProps {
  state: State;
  records: Records;
  saved: RecordsState;
  /** The lap on screen, if it is of the chosen track. */
  current: LapResult | null;
}

export function RecordList({ state, records, saved, current }: ListProps) {
  const here = saved.records.filter((r) => r.track_slug === state.trackSlug);
  const elsewhere = saved.records.length - here.length;
  const lap = current && current.track_slug === state.trackSlug ? current : null;
  const full = here.filter((r) => r.ghost).length >= MAX_GHOSTS;
  return (
    <>
      {saved.error && (
        <p class="invalid" role="alert">
          {saved.error}
        </p>
      )}
      {here.length > 0 && (
        <div class="records" data-testid="records">
          <h3>跑動紀錄</h3>
          <p>
            <small>
              勾選最多 {MAX_GHOSTS} 筆，下次按「跑單圈」時它們會以幽靈車一起跑；第 1
              台也出現在圖表與讀數。不勾選時，幽靈車是上一個已存版本。
            </small>
          </p>
          <div class="scroll">
            <table>
              <thead>
                <tr>
                  <th>幽靈車</th>
                  <th>紀錄</th>
                  <th>圈速（s）</th>
                  <th>比本次（+ 較慢）</th>
                  <th>最高速（m/s）</th>
                  <th>可靠度</th>
                  <th>停站</th>
                  <th />
                </tr>
              </thead>
              {here.map((record) => (
                <Row
                  key={record.id}
                  record={record}
                  records={records}
                  state={state}
                  current={lap}
                  full={full}
                />
              ))}
            </table>
          </div>
        </div>
      )}
      {elsewhere > 0 && (
        <p>
          <small>其他賽道另有 {elsewhere} 筆紀錄，切換預估賽道即可看到。</small>
        </p>
      )}
    </>
  );
}
