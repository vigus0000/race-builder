/** The live estimate: one sentence about the lap, what got better and worse,
 * then every number in three groups.
 */
import type { EstimateResult } from "../api/types";
import { type DeltaRow, deltaRows, mainCostLabel, type Tone } from "../designer/delta";
import { buildable, type State, type Store } from "../designer/store";
import { changes, GLOSS, GROUPS, headline } from "../designer/summary";
import { FailureNote } from "./Sidebar";

/** The word beside a difference: color alone does not tell every reader. */
const VERDICTS: Record<Tone, string> = {
  better: "變好",
  worse: "變差",
  neutral: "改變",
  same: "",
};

function Row({ row }: { row: DeltaRow }) {
  return (
    <tr data-metric={row.key} data-tone={row.tone}>
      <td>
        {row.label}
        {row.unit ? `（${row.unit}）` : ""}
        <small class="gloss">{GLOSS[row.key]}</small>
      </td>
      <td>{row.current}</td>
      <td class="delta">
        {row.tone === "same" ? "—" : row.text}
        <small>{VERDICTS[row.tone]}</small>
      </td>
    </tr>
  );
}

function Result({ estimate, baseName }: { estimate: EstimateResult; baseName: string }) {
  const lap = headline(estimate, baseName);
  const { better, worse } = changes(estimate);
  const rows = new Map(deltaRows(estimate).map((row) => [row.key, row]));
  return (
    <>
      <div class="headline" data-tone-box={lap.tone}>
        <p class="lap">
          預估圈速 <strong>{estimate.current.lap_time_s.toFixed(3)}</strong> s
        </p>
        <p class="verdict">{lap.text}</p>
        {lap.unsure && (
          <p class="unsure">差距在預估誤差（±{estimate.uncertainty_pct}%）以內，不一定真的有差</p>
        )}
      </div>
      {better.length === 0 && worse.length === 0 ? (
        <p>和{baseName}沒有好壞差別。調整左邊的零件看看。</p>
      ) : (
        <ul class="changes">
          <li class="up">變好：{better.join("、") || "無"}</li>
          <li class="down">變差：{worse.join("、") || "無"}</li>
        </ul>
      )}
      <p data-testid="main-cost">主要代價：{mainCostLabel(estimate) ?? "無"}</p>
      <table class="metrics">
        <thead>
          <tr>
            <th>指標</th>
            <th>目前</th>
            <th>和{baseName}比</th>
          </tr>
        </thead>
        {GROUPS.map((group) => (
          <tbody key={group.title}>
            <tr class="group">
              <th colSpan={3}>{group.title}</th>
            </tr>
            {group.keys.map((key) => (
              <Row key={key} row={rows.get(key)!} />
            ))}
          </tbody>
        ))}
      </table>
      <p>
        <small>這是快速預估，圈速誤差 ±{estimate.uncertainty_pct}%。精確結果請跑單圈。</small>
      </p>
    </>
  );
}

export function Estimate({ state, store }: { state: State; store: Store }) {
  const { estimate, estimating, estimateError, baseVersionId, tracks, trackSlug } = state;
  return (
    <section class="panel estimate">
      <h2>即時預估</h2>
      <label>
        預估賽道
        <select
          value={trackSlug}
          onChange={(event) => store.setTrack((event.target as HTMLSelectElement).value)}
        >
          {tracks.map((track) => (
            <option key={track.slug} value={track.slug}>
              {track.name}
            </option>
          ))}
        </select>
      </label>
      <p>基準車：{baseVersionId === null ? "範例車" : "最後存檔或載入的版本"}</p>
      {!buildable(state.quote) && (
        <p class="invalid">
          {state.quote.over ? "超出預算" : "有超出零件目錄的項目"}，無法測試
        </p>
      )}
      {estimating && <p class="busy">計算中…</p>}
      {estimateError && <FailureNote failure={estimateError} />}
      {estimate && (
        <div class={estimating ? "stale" : undefined}>
          <Result estimate={estimate} baseName={baseVersionId === null ? "範例車" : "基準車"} />
        </div>
      )}
    </section>
  );
}
