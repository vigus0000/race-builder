/** Right column: budget, live estimate, saving and the player's cars. */
import { useState } from "preact/hooks";

import type { ExportFile } from "../designer/carFile";
import { deltaRows, mainCostLabel } from "../designer/delta";
import { buildable, type Failure, type State, type Store } from "../designer/store";

/** Small enough to count as zero, so that -0.0 is never shown. */
const NOTHING = 1e-6;

function money(value: number): string {
  return (Math.abs(value) < NOTHING ? 0 : value).toFixed(1);
}

export function FailureNote({ failure }: { failure: Failure }) {
  return (
    <div class="failure" role="alert">
      <p>{failure.message}</p>
      {failure.details.length > 0 && (
        <ul>
          {failure.details.map((detail) => (
            <li key={`${detail.path} ${detail.reason}`}>
              {detail.path}：{detail.reason}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function Budget({ state }: { state: State }) {
  const { quote, budgetLimit } = state;
  return (
    <section class="panel" data-testid="budget" data-over={quote.over}>
      <h2>預算</h2>
      <p class="remaining">
        剩餘 <strong data-testid="budget-remaining">{money(quote.remaining)}</strong>
      </p>
      <p>
        花費 {money(quote.total)}／{money(budgetLimit)}
      </p>
      {quote.over && <p class="invalid">超出預算，不能存檔與測試</p>}
    </section>
  );
}

function Estimate({ state, store }: { state: State; store: Store }) {
  const { estimate, estimating, estimateError, baseVersionId, tracks, trackSlug } = state;
  const cost = estimate && mainCostLabel(estimate);
  return (
    <section class="panel">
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
          <table>
            <thead>
              <tr>
                <th>指標</th>
                <th>目前</th>
                <th>差值</th>
              </tr>
            </thead>
            <tbody>
              {deltaRows(estimate).map((row) => (
                <tr key={row.key} data-metric={row.key} data-tone={row.tone}>
                  <td>
                    {row.label}
                    {row.unit ? `（${row.unit}）` : ""}
                  </td>
                  <td>{row.current}</td>
                  <td class="delta">{row.text}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p data-testid="main-cost">主要代價：{cost ?? "無"}</p>
          <p>圈速預估誤差 ±{estimate.uncertainty_pct}%</p>
        </div>
      )}
    </section>
  );
}

function download(file: ExportFile): void {
  const url = URL.createObjectURL(new Blob([file.text], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = file.filename;
  link.click();
  URL.revokeObjectURL(url);
}

function PlayerForm({ store }: { store: Store }) {
  const [name, setName] = useState("");
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        store.createPlayer(name);
      }}
    >
      <label>
        玩家名稱
        <input value={name} onInput={(e) => setName((e.target as HTMLInputElement).value)} />
      </label>
      <button type="submit">建立玩家</button>
    </form>
  );
}

function Garage({ state, store }: { state: State; store: Store }) {
  const { playerId, cars, carId, carName, canSave } = state;

  function exportDesign() {
    const file = store.exportDesign();
    if (file) download(file);
  }

  async function importFile(event: Event) {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    if (!file) return;
    const text = await file.text();
    // So that choosing the same file again is a change.
    input.value = "";
    store.importDesign(text);
  }

  return (
    <section class="panel">
      <h2>車庫</h2>
      {playerId === null && <PlayerForm store={store} />}
      <label>
        車名
        <input
          value={carName}
          onInput={(e) => store.setCarName((e.target as HTMLInputElement).value)}
        />
      </label>
      <div class="actions">
        <button disabled={!canSave || !carName.trim()} onClick={() => store.saveAsNew(carName)}>
          存成新車
        </button>
        <button disabled={!canSave || carId === null} onClick={() => store.saveVersion()}>
          存成新版本
        </button>
      </div>
      {state.error && <FailureNote failure={state.error} />}
      <ul class="cars">
        {cars.map((car) => (
          <li key={car.id} aria-current={car.id === carId}>
            <span>{car.name}</span>
            <button aria-label={`載入 ${car.name}`} onClick={() => store.load(car.id)}>
              載入
            </button>
          </li>
        ))}
      </ul>
      <div class="actions">
        <button onClick={exportDesign}>匯出目前設定</button>
      </div>
      <label>
        匯入 JSON
        <input type="file" accept=".json,application/json" onChange={importFile} />
      </label>
      <p>
        <small>沒有登入機制：用匯出把目前的設定存成檔案。超出預算的車可以匯入，但不能測試。</small>
      </p>
    </section>
  );
}

export function Sidebar({ state, store }: { state: State; store: Store }) {
  return (
    <aside>
      <Budget state={state} />
      <Estimate state={state} store={store} />
      <Garage state={state} store={store} />
    </aside>
  );
}
