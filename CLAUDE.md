# racebuilder

F1 非正常賽車設計模擬遊戲（網頁）。玩家自行設計賽車（引擎、套件、外觀），再用擬真物理模擬測試；不套用 FIA 規範。

## 規則

- **不得修改 `tests/`（`backend/tests/`、`frontend/tests/`）、校準值或放寬容許誤差來讓測試通過。要改先問使用者。**
- **新增檔案或資料夾時，禁止使用任何涉及管理員權限或變更權限的指令**（例如 `sudo`、`runas`、`chmod`、`chown`、`icacls`、`takeown`、`attrib`、`Set-Acl`、`Set-ExecutionPolicy`）。遇到權限錯誤就停下來告知使用者。
- 開始新階段前先讀本檔與 `docs/`，確認 `make test` 為綠燈。缺少前面階段的產物時，列出缺什麼並停下來問，不要自行補做。
- 先寫測試並確認失敗，再實作。S3 起採 auto mode（使用者 2026-12-04 決定）：階段中不停下來等同意；需要人工核驗或要提方案的問題，在階段完成時一次提出，下一階段開始前核對並修正。
- 只做目前階段的範圍。新點子記到 `docs/ideas.md`，不要實作。
- 每個階段完成後：貼出 `make test` 的輸出、列出假設與待核驗事項、更新本檔。
- 單位一律使用 SI。
- 物理核心放在 `backend/app/sim/`，必須是純函式且結果可重現。

## 契約

`docs/contract.md` 是資料模型、驗證規則、雜湊與 API 錯誤格式的唯一依據。程式與文件不一致時以文件為準。

變更流程（contract.md 第 8 節）：先在 `docs/decisions/` 寫提案，更新 contract.md，再改程式與 fixtures，重新產生下列兩個檔案，最後跑全部測試。

- `shared/contract.schema.json`：在 `backend/` 執行 `.venv\Scripts\python.exe -m app.schemas.export`
- `frontend/src/api/types.ts`：`make gen-types`

兩個檔案都是產生出來的，不要手改；pytest 會檢查它們與程式一致。

## 技術

- 後端：Python 3.11+、FastAPI、Pydantic v2、標準庫 `sqlite3`；測試 pytest、pytest-cov。
- 前端：Vite、TypeScript、Preact、Three.js（只在 `render3d/` 使用，有 WebGL 時才動態載入；回放用 Canvas 2D）；測試 Vitest、@testing-library/preact。

## 目錄結構

```
Makefile
start.bat、start.py        快速啟動（缺套件先安裝，開兩個伺服器與瀏覽器）
CLAUDE.md
requirements.txt           只引用 backend/requirements.txt；版本在那裡改
README.md                  專案介紹、啟動方式與已知限制
changelog.md               變更紀錄（Keep a Changelog 格式，新變更寫在 [Unreleased]）
docs/
  contract.md              資料契約
  physics.md               物理公式、出處與檢驗範圍
  decisions/               契約變更提案與各階段決定
  ideas.md                 新點子（只記錄，不實作）
shared/
  contract.schema.json     產生檔：CarSpec、Track、SimResult 的 JSON Schema
  fixtures/                前後端共用的範例車、賽道（種子賽道 speedway、composite、twisty）、手寫結果、預算案例 budget.json
backend/
  requirements.txt         執行用套件（固定版本）
  requirements-dev.txt     測試用套件（固定版本）
  pytest.ini
  app/
    main.py                create_app(db_path)、GET /api/health
    gen_types.py           OpenAPI → frontend/src/api/types.ts
    api/
      routes.py            players、parts、design、cars、versions 端點
      sim_routes.py        simulate、estimate、tracks、runs 端點
      deps.py              資料庫連線、X-Player-Id、車輛擁有權
      errors.py            統一的錯誤格式
      openapi.py           讓 Track、SimResult 以契約原樣出現在 OpenAPI
    services/
      simulation.py        跑一種測試，先查 runs 快取
      estimate.py          即時預估、main_cost、uncertainty_pct
      budget.py            花費計算（前端 designer/budget.ts 同一規則）
    schemas/
      car.py track.py result.py    契約模型
      api.py sim_api.py errors.py  請求、回應與錯誤本文
      hashing.py                   正規化 JSON、spec_hash、sim_hash、scenario_hash
      migrations.py                CarSpec 版本遷移
      export.py                    產生 contract.schema.json
    db/
      calibration_seed.py  校準值與出處，seed_calibration(conn)
      parts_seed.py        零件目錄與預算上限（遊戲設定）
      seed.py              啟動時寫入校準值、零件目錄與種子賽道
      connection.py        connect(path 或 ":memory:")
      migrate.py           migrate(db_path)、apply_migrations(conn)
      migrations/*.sql     NNN_說明.sql
      repositories/        每個資料表一個模組，連線由參數傳入
    sim/                   物理核心（見「物理核心」一節）
  tests/                   contract_helpers.py 是測試共用工具
  data/                    開發用 SQLite，啟動時自動建立（不進版控）
frontend/
  index.html
  package.json
  vite.config.ts           dev server（5173）、/api 代理到 8000、Vitest 設定
  tsconfig.json
  src/
    main.tsx               進入點
    App.tsx                首頁
    api/types.ts           產生檔
    api/client.ts          設計器與回放用的請求與 ApiFailure
    designer/              設計器邏輯，不依賴 DOM（見「設計器」一節）
    playback/              單圈回放與圖表（見「回放」一節）
    render3d/              3D 車體與塗裝（見「3D 車體」一節）
    ui/                    Preact 元件與樣式
  tests/
```

## 安裝

需要 Python 3.11+、Node.js（開發時使用 22.14）、GNU Make。在專案根目錄執行（Windows PowerShell）：

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
cd ..\frontend
npm.cmd install
cd ..
```

不需要啟用虛擬環境，Makefile 直接呼叫 `.venv` 裡的 Python。

## 指令

只要玩：雙擊 `start.bat`（其他系統 `python start.py`，`--no-browser` 不開瀏覽器）。缺虛擬環境或套件會先安裝，8000 或 5173 被占用時不啟動；Ctrl+C 或關掉視窗結束。它不用 `--reload`，改後端程式要重開；開發用 `make dev`。`start.bat` 只寫 ASCII。

| 指令 | 作用 |
|---|---|
| `make dev` | 同時啟動後端（http://127.0.0.1:8000）與前端（http://localhost:5173），Ctrl+C 結束 |
| `make test` | 跑後端與前端測試；其中一邊失敗仍會跑另一邊 |
| `make test-be` | pytest，含覆蓋率報告 |
| `make test-fe` | Vitest |
| `make gen-types` | 由 FastAPI 的 OpenAPI 產生 `frontend/src/api/types.ts` |

目前這台 Windows 開發機沒有 `make`，改用 `mingw32-make`（例如 `mingw32-make test`）。

前端型別檢查與打包：在 `frontend/` 執行 `npm.cmd run build`。

## API

| 端點 | 說明 |
|---|---|
| `GET /api/health` | `{"status": "ok"}` |
| `POST /api/players` | `{name}` → `{id, name}`；名稱不可重複 |
| `GET /api/parts` | 零件目錄（contract.md 9.3） |
| `GET /api/design` | `{budget_limit, default_car}` |
| `POST /api/cars`、`GET /api/cars` | 建立與列出自己的車 |
| `POST /api/cars/{id}/versions`、`GET …` | 本文直接是 CarSpec；版本只增不改。超出預算或目錄回 422 |
| `POST /api/simulate` | `SimRequest` → `{run_id, cached, elapsed_ms, result}`（contract.md 5、9.1）。超出預算的車回 422 |
| `POST /api/estimate` | `{car, base?, track_slug}` → `EstimateResult`（contract.md 6）。超出預算的車回 422 |
| `GET /api/tracks`、`/api/tracks/{slug}`、`/api/runs/{id}` | contract.md 9.4 |

車輛端點與引用 `car_version_id` 的模擬請求需要 `X-Player-Id` 標頭。缺少或無效回 400，存取別人的車回 403。錯誤格式見 contract.md 9.2。

## Migration

- 檔名 `NNN_說明.sql`，開頭數字是版號，依數字大小套用；版號不可重複。
- 應用程式啟動時只套用版號大於 `PRAGMA user_version` 的檔案。
- 每個檔案與版號更新在同一個交易內；檔案內不要寫交易指令（trigger 的 `BEGIN … END` 不算）。
- 已發布的 migration 不要修改，要改結構就新增檔案。例外：S1 經使用者同意，以 `001_init.sql` 取代 S0 的空檔 `0001_init.sql`。舊的版號 1 開發資料庫要刪掉重建。
- `car_versions` 由觸發器保證 append-only（禁止 UPDATE、DELETE、覆蓋插入）。

## 實作注意

- 契約模型使用 Pydantic strict 模式：不接受字串或布林當數字。
- API 與 services 不做物理計算，只呼叫 `app.sim` 公開的介面（測試會檢查）。
- 校準值、零件目錄與種子賽道每次啟動都以版控中的檔案覆寫資料庫。
- 快取鍵含 `sim_hash`、`model_version`、`scenario_hash`；改數值要提高 `MODEL_SEMVER`，否則舊結果會被命中。
- C1 到 C5 的跨欄位規則寫成「後面那個欄位」的 validator，欄位宣告順序不可調換。
- `spec_hash` 只在後端計算（contract.md 7.1）。任何新增欄位都會改變雜湊。
- 花費與預算上限在 `db/parts_seed.py`，改之前先問。花費規則改動時，前後端兩份實作與 `budget.json` 一起改。
- 超出預算或目錄的車不能存檔也不能測試（contract.md 9.3）。新增會跑模擬的端點時要一併檢查。
- 車輛設定檔（contract.md 9.5）只在前端讀寫。新增 `schema_version` 時，`designer/carFile.ts` 要能讀舊版檔案。

## 進度

- **S0 專案骨架與工具鏈：完成。**
- **S1 契約與資料庫層：完成。** 不含 tracks、runs、TestParams、SimRequest、EstimateResult 與任何模擬。
- **契約 v0.2.0：CarSpec 改動完成**（缸數 6 到 10、單一胎寬、移除燃油欄位）。見 `docs/decisions/0001-s2-prerequisites.md`。
- **契約 v0.3.0：模擬輸出欄位**（`fuel_mass_kg`、`retirement_risk`、警告代碼、`fuel_mode`）。見 `docs/decisions/0002-s2-sim-outputs.md`。
- **S2 物理核心：完成。** 實作後的測試調整與模型已知限制見 `docs/decisions/0004-s2-test-conflicts.md`。
- **契約 v0.4.0：暖胎圈與複合賽道。** 見 `docs/decisions/0005-warmup-lap-composite-track.md`。當時的前胎偏冷已在 S3 處理（`docs/decisions/0007-s3-review.md` 第 5、8 節）。
  - 校準值清單 `docs/decisions/0003-calibration-values.md`（136 筆）已同意；增減鍵或改值要先問。
  - 範圍檢驗上下限在 `docs/physics.md`，不得為了通過而改。
  - `source` 開頭用「公開資料：」「估計：」「遊戲設定：」。「估計：」後至少 10 個字。不得憑記憶填數字再掛出處。
  - 缸數越多油耗越高，且缸數多要有好處（行程短、可轉更高）。
  - 高轉速用超溫降功率與活塞平均速度（影響 `reliability_index`）限制。
- **契約 v0.5.0 與 S3 模擬 API：完成。** 見 `docs/decisions/0006-s3-api.md`，待核驗事項在該檔第 14 節。
  - 熱迭代不收斂已修（直道的轉速上限）；胎熱加入滾動生熱。`MODEL_SEMVER` 0.3.0。
  - 核對後的修正（預估側向 G 取定半徑彎道、`not_converged` 警告、低下壓力範例車散熱）見 `docs/decisions/0007-s3-review.md`。
  - `main_cost` 與 `uncertainty_pct` 的界線是遊戲設定，改之前先問。
- **契約 v0.6.0 與 S4 設計器前端：完成。** 見 `docs/decisions/0008-s4-designer.md`，待核驗事項在該檔第 10 節。
  - 不做登入機制（使用者 2026-12-04 決定）。匯出是把畫面上目前的設定存成 JSON，匯入直接載入、不擋預算。
  - 超出預算不能測試（含即時預估），也不能存檔。
  - 齒比不開放調整。
- **S5 快轉動畫與圖表：完成。** 見 `docs/decisions/0009-s5-playback.md`，待核驗事項在該檔第 11 節。契約與後端沒有改動。
  - S5 起「寫測試並確認失敗」之後直接實作，不停下來等同意（使用者 2026-12-04 同意）；改既有測試、校準值與提交仍要先問。
- **S6 3D 車體與外觀：完成。** 見 `docs/decisions/0011-s6-3d-livery.md`，待核驗事項在該檔第 9 節。契約與後端沒有改動。
- **契約 v0.7.0：引擎可靠度分部件計算：已實作。** 見 `docs/decisions/0010-reliability-tyre-wear.md` 第 12 節。`MODEL_SEMVER` 0.4.0。
  - `reliability_index` 是完賽機率（各部件相乘），`retirement_risk` 是本圈受損程度。煞車與變速箱不列部件。
  - 驗收條件在 `backend/tests/sim/test_reliability_acceptance.py`：一般設計要可靠，只有極端設計退賽。
- **契約 v0.8.0：輪胎磨耗與停站：完成。** 見 0010 第 13、14 節。`MODEL_SEMVER` 0.5.0。
  - 單圈代表賽段中段，磨耗降低抓地力；300 km 比賽依胎壽停 1 到 3 次。直線、彎道、風洞用新胎。
  - 圈速不含換胎時間（使用者 2026-12-08 決定暫時不算）。
  - 高下壓力範例車改用中性胎。
- **回放鎖定一倍速：完成**（使用者 2026-12-08 確認，0011 第 6 節）。
- **S7 易用性與跑動紀錄：完成。** 見 `docs/decisions/0012-s7-usability.md`，待核驗事項在該檔第 7 節。契約與後端沒有改動。

## 設計器（`frontend/src/designer/`）

畫面（`ui/`）只讀 store 的狀態；控制項、範圍、選項與花費只由 `/api/parts` 決定，中文名稱與級距在 `labels.ts`。例外：外觀塗裝的兩個顏色與車號用 `ui/Livery.tsx` 的專用欄位（圖案仍由目錄決定）。

| 模組 | 內容 |
| --- | --- |
| `store.ts` | 狀態與動作：初始化、改值、玩家、存檔、載入、匯出匯入、超出預算時停止預估 |
| `carFile.ts` | 車輛設定檔的寫出與讀入（只檢查結構） |
| `catalog.ts` | 目錄分成六個模組；改值時連動 C1、C3 |
| `budget.ts` | 花費計算 |
| `delta.ts` | 差值列、好壞判定、主要代價 |
| `estimator.ts` | 250 ms debounce，只採用最新一次改動的回應 |
| `path.ts` | 以點號路徑讀寫 CarSpec |
| `units.ts` | 畫面用的易讀單位（L、MJ、kW、mm、kN/m、%）與 SI 互換 |
| `help.ts` | 每個參數的說明；寫的是本模擬的行為，改物理或校準值後要重新核對 |
| `summary.ts` | 預估的結論句、好壞清單、指標分組與白話解釋 |

- `player_id` 存在 `localStorage` 的 `racebuilder.player_id`。
- 首頁只能有一個 `role="status"`（後端狀態），錯誤訊息用 `role="alert"`。
- 零件分頁用 CSS 隱藏其他模組，六個面板都留在頁面上。
- 控制項內部的值一律是 SI；只有數值框與文字用 `units.ts` 換算。
- 新增零件欄位時要一併補 `labels.ts` 與 `help.ts`（測試會檢查）。

## 回放（`frontend/src/playback/`）

只讀 `SimResult` 與 `Track`，不重算物理。畫面在 `ui/Replay.tsx`、`ui/Charts.tsx`、`ui/Drawing.tsx`。做法見 `docs/decisions/0009-s5-playback.md`。

| 模組 | 內容 |
| --- | --- |
| `stateAt.ts` | `stateAt(result, t)`：位置、速度、溫度線性內插；檔位、踏板、`drive_state` 沿用路段起點 |
| `track.ts` | 距離轉俯視座標；車的畫面位置一律由此查出 |
| `player.ts` | 播放時鐘與 `requestAnimationFrame` 驅動；只管時間，固定一倍速 |
| `scene.ts`、`chart.ts` | 回傳繪圖指令（`commands.ts`），測試只看指令 |
| `render.ts` | 唯一碰 Canvas 的地方 |
| `compare.ts` | 200 m 滑動視窗中時間差最大的路段 |
| `records.ts` | 跑動紀錄，存在 `localStorage` 的 `racebuilder.runs`（最多 30 筆，不存時間序列） |
| `diff.ts` | 兩個設計不同的參數（塗裝不算） |
| `replay.ts` | 取賽道、跑 `full` 單圈、跑幽靈車：勾選的紀錄（最多 3 筆），沒勾選時用設計與畫面不同的最新已存版本 |
| `series.ts`、`theme.ts`、`labels.ts` | 取樣查值、顏色、中文名稱 |

- 狀態顏色依契約 A.4，另以文字標出狀態名稱。
- 回放與預估同一條賽道；超出預算不能跑。
- 「跟車」鏡頭（`trackScene` 的 `follow`）：本車在中央、畫面寬 `FOLLOW_SPAN_M`、北方朝上。
- 量版面寬度的 `useWidth` 要放在「有畫布時才掛載」的元件裡。
- jsdom 沒有 Canvas：畫面測試要把 `getContext` 換掉；假的 `cancelAnimationFrame` 只能取消指定的畫格。

## 3D 車體（`frontend/src/render3d/`）

只依設計畫車，不影響模擬。做法見 `docs/decisions/0011-s6-3d-livery.md`。

| 模組 | 內容 |
| --- | --- |
| `geometry.ts`、`mesh.ts` | `buildCarGeometry(car)` 回傳純資料；x 向前、y 向左、z 向上。不得 import three（測試會檢查） |
| `paint.ts` | 車身與車號牌的塗裝指令 |
| `livery.ts` | 色碼與車號的讀取規則 |
| `texture.ts` | 把塗裝指令畫到畫布 |
| `scene.ts` | Three.js 場景；更新時改寫既有網格 |
| `viewer.ts` | 渲染器與軌道相機；只由 `ui/CarView.tsx` 動態載入 |

- jsdom 沒有 WebGL：測試傳入假的 `createRenderer`；手感由使用者在瀏覽器確認。
- 平面方塊保持 8 個頂點、用 `flatShading`（幾何測試靠頂點量俯仰角）。

## 物理核心（`backend/app/sim/`）

入口 `simulate(car, calibration, test, level="L2", fidelity="full")`；公式見 `docs/physics.md`。

| 模組 | 內容 |
| --- | --- |
| `api.py` | `simulate`、四種測試的參數、組出 SimResult、可靠度與損壞流程 |
| `vehicle.py` | 由零件算質量與重心，保存各子系統的校準值 |
| `engine.py`、`drivetrain.py`、`aero.py`、`tire.py`、`wear.py`、`loads.py`、`thermal.py`、`reliability.py` | 元件公式 |
| `pointmass.py`、`singletrack.py` | L1、L2 模型，介面相同（`limit_speed`、`accelerate`、`brake`、`state`） |
| `solver.py` | 封閉圈前後掃描、直線步進、求根 |
| `path.py` | 賽道取樣：原始（`full`）與貼合彎道的約 25 m 分段（`fast`） |
| `lap.py`、`maneuvers.py` | 暖胎一圈後的計時圈、直線與彎道 |
| `samples.py` | 時間序列與警告 |

- 改任何會影響數值的程式，要提高 `constants.py` 的 `MODEL_SEMVER`（contract.md 7.2，現為 0.5.0）。
- `app/sim` 不得 import 資料庫、API、檔案、時間或亂數模組（測試會檢查）。
- 完整的單圈模擬用 `shared/fixtures/tracks/composite.json`（約 3.8 km，大小彎與長直道）。
- L2 單圈每次要算暖胎與計時兩圈。沒有受損的車 `full` 約 3 到 4 秒、`fast` 約 0.5 到 1 秒；受損的車要跑兩次，可達數十秒。
