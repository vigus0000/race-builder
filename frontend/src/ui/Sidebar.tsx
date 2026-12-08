/** Right column: budget, live estimate, saving and the player's cars. */
import { useState } from "preact/hooks";

import type { ExportFile } from "../designer/carFile";
import type { Failure, State, Store } from "../designer/store";
import { Estimate } from "./Estimate";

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
