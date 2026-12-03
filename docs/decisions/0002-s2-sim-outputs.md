# 0002 可靠度損壞與油量模式（OQ-11、OQ-12）

- 日期：2026-12-03
- 狀態：使用者已同意，已套用到契約 v0.3.0、fixtures 與程式

## 1. 使用者的決定

| 編號 | 決定 |
| --- | --- |
| OQ-11 | 可靠度過低會造成車輛受損，影響速度、抓地力等各項指標，並有無法有效行動而退賽的風險 |
| OQ-12 | 燃油依引擎缸數等自動計算，兩種二選一：完賽（300 km）油量，或最後一圈（預設 6.25 km）油量 |

## 2. 建議的契約改動

| 位置 | 改動 |
| --- | --- |
| `SimRequest` | 新增 `fuel_mode`：`race`（預設）或 `final_lap`。屬於測試條件，不在 CarSpec |
| `CarSummary` | 新增 `fuel_mass_kg`（起跑燃油量）；`total_mass_kg` 已含此值 |
| `LapResult` | 新增 `retirement_risk`，0 到 1 |
| `Warning.code` | 新增 `vehicle_damage`、`retired` |
| 附錄 A.5 | 新增 `FINAL_LAP_DISTANCE_M = 6250` |

## 3. 行為

### 3.1 燃油

- 每公尺油耗由引擎規格決定（缸數越多越高），與賽道無關。
- `race` 的油量是 `final_lap` 的 48 倍（300 km / 6.25 km）。
- 同一輛車、同一模式下，四種測試的燃油量與總重相同。
- 一次測試之內車重固定，不計燃油消耗造成的減重。

### 3.2 可靠度與損壞

- `reliability_index` 由熱與活塞平均速度決定。
- 低於 `reliability.damage_below`：功率與抓地力下降，越低下降越多，警告 `vehicle_damage`；`retirement_risk` 由 0 升到 1。
- 低於 `reliability.retire_below`：`retirement_risk = 1`，警告 `retired`（`critical`）。仍輸出以最大損壞計算的圈速，畫面上不應列為有效成績。
- 模擬保持確定性：不擲骰子。以隨機決定是否退賽屬於遊戲層（S4 以後）。
- 損壞只用於 `lap`。其他三種測試視為新車。

## 4. 實作時要改的既有檔案

| 檔案 | 改動 |
| --- | --- |
| `backend/app/schemas/result.py` | 第 2 節的欄位與警告代碼 |
| `shared/fixtures/results/*.json`（需同意） | 四個檔案加 `summary.fuel_mass_kg`，`lap.json` 加 `retirement_risk` |
| `shared/contract.schema.json`、`frontend/src/api/types.ts` | 重新產生 |
| `docs/contract.md` | 第 2 節 |

預期不需要修改 `backend/tests/` 的既有測試程式。

## 5. 之後的階段

`runs` 的快取鍵（contract.md 7.2）沒有包含 `fuel_mode` 與 `TestParams`，不同半徑或油量模式會撞到同一筆快取。S3 建立 `runs` 前需要補上。
