# Changelog

本專案的重要變更記錄在這個檔案。

格式依照 [Keep a Changelog 1.1.0](https://keepachangelog.com/zh-TW/1.1.0/)，版號採用 [Semantic Versioning](https://semver.org/lang/zh-TW/)。版號對應資料契約（`docs/contract.md`）的版本；1.0.0 之前的版本可能有不相容的變更。各版的設計決定見 `docs/decisions/`。

## [Unreleased]

## [0.8.0] - 2026-12-08

### Added

- 輪胎磨耗：由軸力做功與胎溫算出前、後軸胎壽。單圈代表賽段中段，磨耗降低抓地力、影響圈速。
- 300 km 比賽依胎壽停 1 到 3 次；停 3 次仍撐不到時影響可靠度，並發出 `tyre_wear` 警告。
- `LapResult` 新增 `tyre_life_front_m`、`tyre_life_rear_m`、`pit_stops` 與兩個輪胎可靠度部件。
- 跑動紀錄：把單圈存在瀏覽器、列表比較差異，最多勾選 3 筆以幽靈車一起跑。
- 每個可調參數有可展開的說明。
- 零件控制項的加減按鈕、單項花費、基準值與「還原」。
- 快速啟動 `start.bat` 與 `start.py`：缺套件先安裝，啟動後端與前端並開瀏覽器。
- `README.md` 與根目錄的 `requirements.txt`。

### Changed

- 標題改為「賽車設計模擬遊戲」。
- 零件面板改為分頁，數值以易讀單位顯示（L、MJ、kW、mm、kN/m、%）。
- 即時預估改為一句結論、變好與變差清單、分組指標。
- 高下壓力範例車改用中性胎。
- 模擬模型版本 `MODEL_SEMVER` 0.5.0，舊版的快取結果不再使用。

### Removed

- 回放的 5、20、60 倍速按鈕，回放固定一倍速。

### Fixed

- 彎道極速不再隨引擎轉速上限而有微小差異。

## [0.7.0] - 2026-12-07

### Added

- 單圈回放：俯視賽道、依駕駛狀態著色的車點與尾跡、時間軸、即時讀數、速度、檔位與溫度對距離的圖表、整圈比較表與警告。
- 以車輛上一個已存版本作為幽靈車，並標出時間差最大的路段。
- 回放的播放速度 5、20、60 倍。
- 回放的「跟車」鏡頭。
- 3D 車體：依設計即時改變外形，可旋轉與縮放。沒有 WebGL 時顯示說明。
- 塗裝編輯器：主色、副色、圖案與車號。
- 套件 `three` 與 `@types/three`。

### Changed

- 可靠度改為各部件完賽機率相乘（引擎熱、引擎機械），超出閾值越多，危險度放大越快。
- `retirement_risk` 改為本圈受損程度；引擎受損只扣功率，不再扣抓地力。
- 引擎機械磨耗依實際轉速計算，不看設定的轉速上限。
- 引擎熱改取路段中點車速，`fast` 與 `full` 的引擎溫度更接近。
- `MODEL_SEMVER` 0.4.0。舊格式的已存結果讀取時回 `not_found`。

## [0.6.0] - 2026-12-04

### Added

- 設計器畫面：六個模組的零件面板、預算、即時預估與差值、車庫。
- 零件目錄與預算上限 1300（遊戲設定）。
- 目前設定的 JSON 匯出與匯入（不做登入機制）。
- `GET /api/design`。
- `shared/fixtures/budget.json`：前後端共用的花費案例。

### Changed

- 超出預算或零件目錄的車不能存檔、模擬與預估；`/api/simulate` 與 `/api/estimate` 回 422。

## [0.5.0] - 2026-12-04

### Added

- API：`POST /api/simulate`、`POST /api/estimate`、`GET /api/tracks`、`/api/tracks/{slug}`、`/api/runs/{id}`。
- 模擬結果快取（migration `002_sim.sql`：`tracks`、`runs`）。
- 種子賽道 `speedway`（低下壓力）與 `twisty`（高下壓力）；`composite` 為中下壓力。
- 快速精度 `fast`。
- 即時預估的主要代價 `main_cost` 與誤差 `uncertainty_pct`。
- 警告代碼 `not_converged`。

### Changed

- 預估的側向 G 改取 100 m 定半徑彎道。
- 低下壓力範例車加大散熱。
- `MODEL_SEMVER` 0.3.0。

### Fixed

- 單圈熱迭代偶爾不收斂。
- 前胎偏冷：胎熱加入滾動生熱。範例車圈速約改變 −1.4 到 +0.2 s。

## [0.4.0] - 2026-12-03

### Added

- 物理核心 `backend/app/sim/`：L1 質點與 L2 單軌模型；單圈、直線、彎道、風洞四種測試。
- 136 筆校準值與出處，公式文件 `docs/physics.md`。
- 複合型賽道 `composite`（約 3.8 km）。
- `CarSummary.fuel_mass_kg`、`LapResult.retirement_risk`、警告代碼 `vehicle_damage` 與 `retired`。
- `SimRequest.fuel_mode`（本版只定義，0.5.0 起可用）。

### Changed

- L2 單圈為暖胎一圈後的計時圈，胎溫在圈內持續變化。

## [0.2.0] - 2026-12-03

### Added

- 常數 `RACE_DISTANCE_M`（300 km）；起跑燃油量改由模擬器計算。

### Changed

- 缸數範圍改為 6 到 10。
- 前後胎寬合併為單一的 `tires.width_m`。
- 快取鍵改用排除塗裝的 `sim_hash`。
- **不相容：** 舊格式的車輛設定不再通過驗證，沒有遷移函式；存過車的開發資料庫需刪除重建。

### Removed

- `weight.fuel_mass_kg`。

## [0.1.0] - 2026-12-03

### Added

- 專案骨架：FastAPI 後端、Vite + TypeScript + Preact 前端、`make dev` 與 `make test`。
- 資料契約 `docs/contract.md` 與 Pydantic 模型 `CarSpec`、`Track`、`SimResult`（SI 單位）。
- SQLite 資料庫與 migration；車輛版本只增不改。
- 玩家、零件、車輛與版本的 API，統一的錯誤格式。
- `spec_hash`、JSON Schema 快照與前端型別產生（`make gen-types`）。

[Unreleased]: https://github.com/vigus0000/race-builder/compare/main...HEAD
[0.8.0]: https://github.com/vigus0000/race-builder/compare/01c9bcf...main
[0.7.0]: https://github.com/vigus0000/race-builder/compare/c7f4f67...01c9bcf
[0.6.0]: https://github.com/vigus0000/race-builder/compare/09dd903...c7f4f67
[0.5.0]: https://github.com/vigus0000/race-builder/compare/16c304c...09dd903
[0.4.0]: https://github.com/vigus0000/race-builder/compare/64d00c0...16c304c
[0.2.0]: https://github.com/vigus0000/race-builder/compare/4b76605...64d00c0
[0.1.0]: https://github.com/vigus0000/race-builder/commits/4b76605
