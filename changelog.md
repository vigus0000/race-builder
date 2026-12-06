# 變更紀錄

本專案依開發階段（S0、S1…）記錄變更，新的在上面。目前沒有發布版號。

## 引擎可靠度分部件計算，契約 v0.7.0（2026-12-04）

尚未提交。公式、決定與輪胎磨耗提案見 `docs/decisions/0010-reliability-tyre-wear.md`。

### 變更

- 可靠度改為各部件完賽機率相乘（引擎熱、引擎機械）。超出閾值越多，危險度放大越快。
- `retirement_risk` 改為本圈受損程度；引擎受損只扣功率，不再扣抓地力。
- 引擎機械磨耗看實際轉速，不看設定的轉速上限。
- 引擎熱改取路段中點車速，`fast` 與 `full` 的引擎溫度更接近。
- `MODEL_SEMVER` 0.4.0。舊格式的已存結果讀取時回 `not_found`。
- 回放的整圈表顯示可靠度、各部件與本圈受損程度。

### 測試

- 經同意改寫或調整既有的可靠度相關測試；新增驗收、契約與回放表格測試。
- `sim/test_lap_convergence.py` 的 8 個案例尚未更新（等同意）。

## S6 3D 車體與外觀（2026-12-04）

尚未提交。做法與核對事項見 `docs/decisions/0011-s6-3d-livery.md`。契約與後端沒有改動。

### 新增

- `frontend/src/render3d/`：由設計算出車體幾何（純資料）、塗裝繪圖指令、Three.js 場景與軌道相機。
- 設計器的「3D 車體」面板。沒有 WebGL 時顯示說明。
- 塗裝編輯器：主色與副色可點色票或輸入色碼，圖案，車號。
- 回放的「跟車」鏡頭。
- 套件 `three` 與 `@types/three`。

### 已知限制

- 車鼻、懸臂、輪圈等是固定造型；缸數、煞車、彈簧、冷卻在 3D 上沒有反映。
- 回放仍是俯視圖，沒有 3D 回放。

### 提案中（尚未實作）

- 輪胎磨耗：`docs/decisions/0010-reliability-tyre-wear.md` 第 13 節。
- 回放鎖定一倍速：要先同意修改 S5 的測試。

## S5 快轉動畫與圖表（2026-12-04）

提交 `5046431`。做法與核對事項見 `docs/decisions/0009-s5-playback.md`。契約與後端沒有改動。

### 新增

- `frontend/src/playback/`：取某一時間的狀態、賽道座標、播放時鐘（5、20、60 倍）、俯視圖與圖表的繪圖指令、兩車差異最大的路段、幽靈車。
- 設計器下方的「單圈回放」：俯視賽道、依狀態著色的車點與尾跡、幽靈車（上一版）、時間軸、即時讀數、速度、檔位與溫度對距離的圖表、整圈比較表、警告。
- 前端的 `GET /api/tracks/{slug}` 與 `POST /api/simulate` 呼叫。

### 已知限制

- 沒有 3D；不回放直線、彎道與風洞測試。
- 沒有已存版本（含匯入的車）時沒有幽靈車。
- 受損車的 `full` 單圈要數十秒，畫面只顯示「模擬中」。

## S4 設計器前端，契約 v0.6.0（2026-12-04）

提交 `c7f4f67`。提案、花費表與核對事項見 `docs/decisions/0008-s4-designer.md`。

### 新增

- 設計器畫面：六個模組的零件面板、預算、即時預估與差值、車庫。
- 零件目錄與預算上限 1300（遊戲設定）。超出預算或超出目錄的車不能存檔、模擬與預估（422）。
- `GET /api/design`。
- 目前設定的 JSON 匯出與匯入（取代登入機制）。匯入不擋預算。
- `shared/fixtures/budget.json`：前後端共用的花費案例。

### 變更

- 零件目錄不再是空的。經同意修改 `backend/tests/test_api.py` 的兩個測試。
- 超出預算的車不能模擬與預估，`/api/simulate` 與 `/api/estimate` 因此多了 422 的情況。

### 已知限制

- 齒比不能在設計器調整。
- 花費只能隨數值增加，迎風面積越小越好卻不收費。
- 之後調高花費時，已存的車可能變成超出預算，載入後不能測試。

## S3 模擬 API 與測試功能，契約 v0.5.0（2026-12-04）

提交 `09dd903`。提案與量測見 `docs/decisions/0006-s3-api.md`。

### 新增

- `POST /api/simulate`、`POST /api/estimate`、`GET /api/tracks`、`/api/tracks/{slug}`、`/api/runs/{id}`。
- `backend/app/services/`：模擬與快取、即時預估。
- migration `002_sim.sql`：`tracks`、`runs`。啟動時寫入校準值與三條種子賽道。
- 種子賽道 `speedway`（低下壓力）、`twisty`（高下壓力），`composite` 為中下壓力。
- `fast` 精度（`app/sim/path.py`）。
- `sim_hash`、`scenario_hash`。
- `main_cost`：單項界線加加權界線。`uncertainty_pct`：沒有受損 0.9，受損 2.9。
- 核對後（`docs/decisions/0007-s3-review.md`）：預估的 `ay_max_g` 改取 100 m 定半徑彎道；新增警告代碼 `not_converged`；範例低下壓力車加大散熱。

### 修正

- 單圈熱迭代偶爾不收斂（S2）：直道上前向步會跨過轉速上限。部分車的圈速改變，最大 0.014%。
- 前胎偏冷（v0.4.0 起）：胎熱加入滾動生熱 `C_rr·Fz·v`，`tire.heat_fraction` 0.04 改 0.025。範例車圈速約改變 −1.4 到 +0.2 s。
- `MODEL_SEMVER` 升到 0.3.0。

### 已知限制

- 過熱嚴重的車熱迭代仍可能剛好超過門檻，結果帶 `not_converged`。
- 受損車的單圈很慢，`fast` 誤差可達 2.9%。
- `/api/estimate/sweep` 不做，記在 `docs/ideas.md`。

## 契約 v0.4.0：暖胎圈與複合賽道（2026-12-03）

提交 `16c304c`（含下面的 S2）。提案見 `docs/decisions/0005-warmup-lap-composite-track.md`。

### 新增

- 複合型賽道 `shared/fixtures/tracks/composite.json`：約 3.8 km，R21 到 R222 的彎道與最長 844 m 直道。
- `backend/tests/sim/test_warmup_composite.py`：7 個測試。提交後經同意把「一圈暖不熱冷胎」的測試改用複合賽道，門檻不變（提交 `09dd903`）。後端 1033 個、前端 3 個測試通過。

### 變更

- L2 單圈改為「暖胎一圈後的計時圈」。胎溫由暖胎起始溫度帶入，圈內持續變化；原本是無限重複圈的週期解。引擎、煞車、ERS 不變。
- `MODEL_SEMVER` 升到 0.2.0。

### 已知限制

- 前胎仍低於最佳溫度，計時圈中持續下降（S3 已處理）。

## S2 物理核心（2026-12-03）

提交 `16c304c`。完成時後端 1026 個、前端 3 個測試通過；後端覆蓋率 99%。

### 新增

- `backend/app/sim/`：`simulate()`，L1 質點與 L2 單軌模型；`lap`、`straight`、`corner`、`wind` 四種測試。
- 校準值 136 筆：`backend/app/db/calibration_seed.py`（清單 `docs/decisions/0003-calibration-values.md`，已同意）。尚未在應用程式啟動時寫入資料庫（S3 已完成）。
- `docs/physics.md`：公式、出處、使用的校準鍵、範圍檢驗。最高速範圍比照 F1 已知紀錄定為 340 到 413 km/h。
- `backend/tests/sim/`：155 個測試。實作後經同意調整兩個測試的條件（`docs/decisions/0004-s2-test-conflicts.md`）。
- 測試套件 `hypothesis==6.170.27`。

### 變更（契約 v0.3.0）

- `SimRequest` 新增 `fuel_mode`（`race`、`final_lap`），目前只有文件，S3 實作端點。
- `CarSummary` 新增 `fuel_mass_kg`；`LapResult` 新增 `retirement_risk`；警告代碼新增 `vehicle_damage`、`retired`。
- 附錄 A.5 新增 `FINAL_LAP_DISTANCE_M`。
- `shared/fixtures/results/`、`contract.schema.json`、`types.ts` 同步更新。
- calibration repository 新增 `upsert`。

### 已知限制

- L2 單圈的前胎偏冷，單圈彎中抓地低於定半徑測試。
- 沒有節溫器；引擎不會燒毀。
- 坡度、側傾與路面抓地倍率沒有自動測試。
- `make test` 約 6 分鐘。

## 契約 v0.2.0（2026-12-03）

提交 `64d00c0`。提案見 `docs/decisions/0001-s2-prerequisites.md`。後端 870 個、前端 3 個測試通過。

### 變更

- `power_unit.cylinders` 範圍改為 6 到 10。
- `tires.front_width_m`、`tires.rear_width_m` 合併為 `tires.width_m`。
- 快取鍵改用排除 `livery` 的 `sim_hash`（S3 實作）。
- 決定零件校準資料的來源方式：公開資料為主，其餘標明估計。
- 新增常數 `RACE_DISTANCE_M`（300 km），起跑燃油量由模擬器自動計算（S2 實作）。

### 移除

- `weight.fuel_mass_kg`。

### 升級注意

- 舊格式的 CarSpec 不再通過驗證，`schema_version` 仍是 1，沒有遷移函式。開發資料庫若存過車需刪除重建。

## S1 契約與資料庫層（2026-12-03）

提交 `4b76605`。依 `docs/contract.md` v0.1.0（`schema_version = 1`）。本階段不含任何物理計算。

### 新增

- 契約文件 `docs/contract.md`。
- Pydantic v2 模型 `CarSpec`、`Track`、`SimResult`（SI 單位）。`CarSpec` 驗證數值範圍與跨欄位規則 C1 到 C5，拒絕未知欄位。
- `spec_hash`：正規化 JSON 的 SHA-256（contract.md 7.1）。
- CarSpec 版本遷移的入口，目前版本為 1。
- migration `001_init.sql`：`players`、`cars`、`car_versions`、`calibration`、`parts_catalog`。
  - `car_versions` 只增不改，觸發器禁止 UPDATE、DELETE 與覆蓋插入。
  - `calibration.source` 不可為空白。
- `backend/app/db/repositories/`：每個資料表一個模組，連線由參數傳入。
- API，車輛端點以 `X-Player-Id` 標頭識別玩家：
  - `POST /api/players`
  - `GET /api/parts`
  - `POST /api/cars`、`GET /api/cars`
  - `POST /api/cars/{id}/versions`、`GET /api/cars/{id}/versions`
- 統一的錯誤回應格式（contract.md 9.2）。
- `make gen-types`：由 FastAPI 的 OpenAPI 產生 `frontend/src/api/types.ts`。
- JSON Schema 快照 `shared/contract.schema.json`。
- `shared/fixtures/`：範例車、賽道與手寫的模擬結果。範例數值只示範格式，不是真實數據。
- 契約、資料庫、repository 與 API 的測試。

### 變更

- `backend/requirements.txt` 新增 `pydantic==2.14.4`。
- 資料庫連線與 migration 執行拆成 `db/connection.py` 與 `db/migrate.py`。

### 移除

- S0 的空 migration `0001_init.sql`，由 `001_init.sql` 取代。

### 升級注意

- S0 建立的開發資料庫（`backend/data/racebuilder.db`）版號已經是 1，不會套用 `001_init.sql`，需要刪除後重建。
- 需重新安裝後端套件：在 `backend/` 執行 `.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`。

### 尚未包含

- tracks 與 runs 的端點和資料表、`TestParams`、`SimRequest`、`EstimateResult`、任何模擬。
- 零件目錄資料（`parts_catalog` 是空的），以及 contract.md 9.3 的範圍檢查，預計 S4。

### 測試

- 後端 885 個、前端 3 個測試通過；後端覆蓋率 99%。

## S0 專案骨架與工具鏈（2026-12-03）

提交 `6c6483a`。

### 新增

- 後端 FastAPI 應用程式與 `GET /api/health`。
- SQLite migration，以 `PRAGMA user_version` 記錄版號。
- 前端 Vite、TypeScript、Preact 首頁，顯示標題與後端健康狀態。
- Makefile 指令：`make dev`、`make test`、`make test-be`、`make test-fe`。
- pytest 與 Vitest 測試。

### 後續調整

- 提交 `fde03f3`：`.claude/` 不再納入版控。
