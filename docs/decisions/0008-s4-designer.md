# 0008 S4 設計器前端

- 日期：2026-12-04
- 狀態：使用者於 2026-12-04 同意 P1 到 P7，並追加不做登入、改做 JSON 匯出匯入。匯出匯入與「超出預算仍可預估」由第 11 節取代
- 對應：契約 9.3（預算與零件目錄，草案）、OQ-4

## 1. 範圍

S4 任務的五項：六個模組的零件面板、預算、即時預估、存檔與載入、後端存檔時驗證預算。不做動畫與 3D。

前置產物沒有缺。`parts_catalog` 目前是空的，填入資料屬於本階段。

## 2. 需要同意的事

| 編號 | 事項 | 建議 |
| --- | --- | --- |
| P1 | 契約改為 v0.6.0：定案 9.3，新增 `GET /api/design` | 見第 3、4 節 |
| P2 | 預算上限與花費表（遊戲設定） | 上限 1300，表見第 5 節 |
| P3 | `power_unit.gear_ratios` 是陣列，目錄的「一列一個欄位」放不下 | S4 不開放調整，沿用目前車的值 |
| P4 | 即時預估的基準車 | 最後一次存檔或載入的版本；都沒有時用範例車 |
| P5 | 差值的顏色方向 | 見第 6.3 節 |
| P6 | 跨欄位規則 C1、C3 會讓單改一個欄位就驗證失敗 | 前端自動連動，見第 6.2 節。C2、C4、C5 只顯示伺服器的錯誤 |
| P7 | 兩個既有測試與「啟動時寫入目錄」衝突，需要修改 | 見第 7 節 |

S3 起是 auto mode，但本階段任務要求「先寫測試，全部失敗給你看，同意後才實作」。這一關照任務做；同意之後恢復 auto mode，問題在階段結束時一次提出。

## 3. 零件目錄（9.3 定案）

`parts_catalog` 的結構不變。列分三種：

| 種類 | `key` | `min_value`、`max_value` | 花費 | 控制項 |
| --- | --- | --- | --- | --- |
| 範圍 | 欄位路徑 | 有 | 在 `min_value` 為 0，線性增加到 `max_value` 的 `cost` | 滑桿與數字框 |
| 選項 | `路徑=值` | 無 | 選中那一列的 `cost` | 下拉選單 |
| 自由 | 欄位路徑 | 無 | 固定 `cost` | 只用於兩個顏色欄位 |

- 範圍列的可調範圍一律取第 3 節的驗證範圍。目的是不限制「非正常」設計，由預算形成取捨。
- 除 `schema_version`、`unlocks`、`power_unit.gear_ratios` 外，CarSpec 的每個欄位都有列。沒有列的欄位不花費、不能調。
- `缸數`、`翼片數` 用選項列。
- 目錄與預算上限放在 `backend/app/db/parts_seed.py`，每次啟動時整張表覆寫，做法同校準值。

花費計算（前後端各寫一份，共用 `shared/fixtures/budget.json` 的案例）：

- 依路徑加總各欄位花費。
- 超出預算的判定：`總花費 − 上限 > 1e-6`。剛好等於上限可以存。
- 範圍列的值超出 `min_value` 到 `max_value`，或選項沒有對應的列，該欄位記為「無效」，不計花費。

## 4. API

### 4.1 `GET /api/design`

| 欄位 | 型別 | 說明 |
| --- | --- | --- |
| `budget_limit` | float | 預算上限 |
| `default_car` | CarSpec | 範例車，設計器的起點 |

前端需要上限與起始車，目前沒有端點可以取得。

### 4.2 存檔驗證

`POST /api/cars/{id}/versions` 在 CarSpec 驗證通過後檢查目錄與預算，不通過回 422 `validation_error`，不寫入：

| 情況 | `details[].path` |
| --- | --- |
| 超出預算 | `budget` |
| 值超出可調範圍，或選項不在目錄 | 該欄位路徑 |

（已由第 11 節取代：超出預算的車也不能模擬與預估。）S4 之前存的版本照常讀取。

## 5. 花費表（遊戲設定，上限 1300）

範圍列（`cost` 是在最大值的花費）：

| 路徑 | 最小 | 最大 | cost |
| --- | --- | --- | --- |
| `power_unit.displacement_m3` | 0.0005 | 0.012 | 600 |
| `power_unit.boost_ratio` | 1.0 | 4.0 | 150 |
| `power_unit.max_rpm` | 4000 | 22000 | 200 |
| `power_unit.ers_capacity_J` | 0 | 5e7 | 200 |
| `power_unit.ers_power_W` | 0 | 1.5e6 | 200 |
| `aero.front_wing.area_m2` | 0.05 | 1.5 | 60 |
| `aero.rear_wing.area_m2` | 0.05 | 1.5 | 60 |
| `aero.diffuser_angle_deg` | 0 | 30 | 60 |
| `tires.width_m` | 0.20 | 0.55 | 80 |
| `brakes.disc_diameter_m` | 0.20 | 0.45 | 60 |
| `cooling.radiator_area_m2` | 0.05 | 1.5 | 80 |
| `cooling.inlet_area_m2` | 0.005 | 0.15 | 20 |

花費 0 的範圍列（調校或位置，不是硬體）：兩個翼角、兩個離地高度、`frontal_area_m2`、軸距、前後輪距、彈簧、阻尼、防傾桿、滾動半徑、煞車分配、壓艙三欄、車號。

選項列：

| 路徑 | 選項與 cost |
| --- | --- |
| `power_unit.cylinders` | 6: 100、7: 120、8: 140、9: 160、10: 180 |
| `power_unit.aspiration` | na: 0、turbo: 80 |
| 前後翼 `elements`（各自） | 1: 10、2: 20、3: 30、4: 40、5: 50 |
| `chassis.monocoque_material` | aluminium: 40、carbon_composite: 120、titanium: 160 |
| `chassis.suspension_type` | pushrod: 20、pullrod: 30 |
| `tires.compound` | hard: 20、medium: 40、soft: 70 |
| `brakes.material` | steel: 20、carbon_carbon: 80 |
| `livery.pattern` | 四種都是 0 |

自由列：`livery.primary_color`、`livery.secondary_color`，cost 0。

在專案外用這張表算出的花費：

| 車 | 花費 | 剩餘 |
| --- | --- | --- |
| 範例車 | 951.8 | 348.2 |
| 低下壓力範例車 | 826.2 | 473.8 |
| 中下壓力範例車 | 1010.0 | 290.0 |
| 高下壓力範例車 | 1196.6 | 103.4 |

每個欄位都取最貴約 2470，無法全部拿滿。

已知限制：花費只能隨數值增加。`frontal_area_m2` 越小越好但無法收費（OQ-10 的延續）。

## 6. 前端

### 6.1 結構

邏輯在不依賴 DOM 的模組，畫面只讀 store。

| 檔案 | 內容 |
| --- | --- |
| `src/api/client.ts` | `fetch` 包裝，錯誤轉為 `ApiFailure` |
| `src/designer/budget.ts` | `quote(parts, car, limit)` |
| `src/designer/catalog.ts` | 目錄分成六個模組；讀寫欄位；C1、C3 連動 |
| `src/designer/delta.ts` | 差值列、好壞判定、主要代價名稱 |
| `src/designer/estimator.ts` | 250 ms debounce；只採用最新一次變動的回應 |
| `src/designer/store.ts` | 狀態與動作：初始化、改值、建立玩家、存檔、載入 |
| `src/ui/` | Preact 元件 |

欄位的中文名稱、單位與滑桿級距是呈現資訊，放在前端；有哪些控制項、範圍、選項與花費只由 `/api/parts` 決定。

過期回應：每次改值就讓先前所有請求失效，不論回應先後。送出較早、回來較晚的回應，以及在 debounce 等待期間回來的舊回應，都丟棄。

### 6.2 C1、C3 連動

| 改動 | 自動調整 |
| --- | --- |
| `aspiration` 改為 `na` | `boost_ratio` 設為 1.0 |
| `aspiration` 改為 `turbo` | `boost_ratio` 原為 1.0 時改用範例車的值 |
| `ers_capacity_J` 改為 0 | `ers_power_W` 設為 0 |
| `ers_capacity_J` 由 0 改為大於 0 | `ers_power_W` 改用範例車的值 |

### 6.3 差值顏色

| 越小越好 | 越大越好 | 不上色 |
| --- | --- | --- |
| 圈速、300→0 煞車距離、引擎最高溫、阻力、總質量 | 最高速、側向 G、可靠度、下壓力、峰值功率 | 最高胎溫 |

差值四捨五入到顯示位數後為 0，視為沒有變化。圈速旁顯示 `uncertainty_pct`。

### 6.4 玩家與存檔

- `player_id` 存在 `localStorage` 的 `racebuilder.player_id`。沒有時請使用者輸入名稱建立玩家。
- 存的編號被伺服器拒絕（400）時清掉，重新建立。
- 沒有登入機制：清掉瀏覽器資料後，原本的名稱無法取回。
- 「存成新車」建立車再存版本；「存成新版本」存到目前的車。超出預算、有無效欄位或沒有玩家時兩個都停用。
- 預估用的賽道可選，預設 `composite`。

## 7. 需要修改的既有測試（P7，已同意並套用）

`backend/tests/test_api.py`：

```diff
-def test_parts_catalog_starts_empty(tmp_path):
+def test_parts_catalog_is_seeded_at_startup(tmp_path):
     with api_client(tmp_path / "test.db") as client:
         response = client.get("/api/parts")
 
     assert response.status_code == 200
-    assert response.json() == []
+    assert response.json() != []
 
 
 def test_parts_catalog_lists_rows(tmp_path):
     db_path = tmp_path / "test.db"
     with api_client(db_path) as client:
         from app.db.repositories import parts_catalog
 
         with file_db(db_path) as conn:
+            conn.execute("DELETE FROM parts_catalog")
             parts_catalog.create(conn, "tires.compound=soft", cost=5.0)
```

其他既有測試存的車（範例車、改轉速與顏色、翼角 35 度）在第 5 節的花費下都在預算內。

## 8. 新增的測試

| 檔案 | 內容 |
| --- | --- |
| `shared/fixtures/budget.json` | 花費計算案例，前後端共用 |
| `backend/tests/test_budget.py` | 共用案例 |
| `backend/tests/test_parts_catalog.py` | 啟動時寫入的目錄：欄位涵蓋、範圍與選項合法、重啟覆寫 |
| `backend/tests/test_api_design.py` | `GET /api/design`、存檔時的預算驗證 |
| `frontend/tests/budget.test.ts` | 共用案例 |
| `frontend/tests/catalog.test.ts` | 模組分組、控制項種類、讀寫與 C1、C3 連動 |
| `frontend/tests/delta.test.ts` | 好壞判定、主要代價 |
| `frontend/tests/estimator.test.ts` | debounce 與過期回應 |
| `frontend/tests/client.test.ts` | 請求格式與錯誤轉換 |
| `frontend/tests/store.test.ts` | 初始化、玩家、改值、預算、存檔、載入 |
| `frontend/tests/designer.test.tsx` | 畫面：面板、控制項、預算、差值顏色、存檔按鈕 |

測試不寫死第 5 節的花費數字，只檢查不變量（範例車都在預算內、每欄取最貴會超出），之後調整手感不需要改測試。

## 9. 車輛構建紀錄的匯出與匯入（已由第 11 節取代）

不做登入機制。改讓玩家把車存成 JSON 檔，換瀏覽器、清掉資料或重建資料庫後可以匯回來。

### 9.1 檔案格式 `CarRecord`

| 欄位 | 型別 | 說明 |
| --- | --- | --- |
| `format` | string | 固定 `racebuilder.car` |
| `format_version` | int | 固定 1 |
| `name` | string | 車名，規則同建立車輛 |
| `versions` | CarSpec[] | 至少 1 個，舊的在前 |

只含設計本身，不含玩家、編號與雜湊。版本編號在匯入時由 1 重新編起。

### 9.2 端點

| 端點 | 說明 |
| --- | --- |
| `GET /api/cars/{id}/export` | 回傳 `CarRecord`。需要 `X-Player-Id` 與擁有權；車沒有任何版本回 `not_found` |
| `POST /api/cars/import` | 本文是 `CarRecord`，需要 `X-Player-Id`。建立一台新車與全部版本，回 201 `{car, versions}` |

匯入是存檔的一種，每個版本都做契約驗證與第 4.2 節的目錄、預算檢查。任何一個版本不通過就整份不寫入，`details[].path` 以 `versions[i].` 開頭。

### 9.3 畫面

- 車庫清單的每台車有「匯出」按鈕，下載 `<車名>.json`。
- 「匯入 JSON」選檔後建立新車，載入最後一個版本並設為基準車。
- 匯出匯入都需要先建立玩家。
- 只匯出已存檔的版本；畫面上尚未存檔的變更不在檔案裡。

### 9.4 測試

`backend/tests/test_api_car_record.py`、`frontend/tests/car_record.test.tsx`。

已知限制：之後調整花費使舊版本超出預算時，含有該版本的檔案會匯入失敗。

## 10. 實作結果與待核驗事項

### 10.1 提案之外加的兩個防護

實作 store 時發現：存成新車分兩步（建車、存版本），版本若被伺服器拒絕（例如 C4、C5），會留下一台無法刪除的空車。因此加上：

- 即時預估回 `validation_error` 時停用存檔按鈕。
- 用同一個車名重試時沿用那台空車。改了車名再存，空車仍會留著。

測試在 `frontend/tests/store_save.test.ts`（實作前 5 個全部失敗）。

### 10.2 瀏覽器實測

在無頭 Edge 上接真的後端（暫存資料庫）與 Vite 走過一次：首次預估、建立玩家、存新車、改翼角看差值、超出預算、C4 錯誤、存第二版、匯出、清掉 `localStorage` 後用新玩家匯入、匯入壞檔案。頁面沒有錯誤；窄畫面沒有水平捲動。沒有測 `make dev` 本身。

### 10.3 待核驗（V2、V3 已由第 11 節回答）

| 編號 | 事項 | 目前做法 |
| --- | --- | --- |
| V1 | 花費表與上限 1300 的手感 | 第 5 節，需要試玩 |
| V4 | 錯誤訊息直接顯示欄位路徑，例如 `car.aero.ride_height_rear_m` | 未翻成中文名稱 |
| V5 | `CLAUDE.md` 被 `.gitignore` 排除，更新不會進版控 | 維持現狀 |

## 11. 使用者修正（2026-12-04）

使用者說明：匯出是把目前的車子設定匯出；匯入直接匯入，不擋；超出預算就無法測試，平常設計時也一樣。

| 項目 | 做法 |
| --- | --- |
| 匯出 | 畫面上目前的設計，含未存檔的改動。不需要玩家 |
| 匯入 | 直接載入設計器，不寫入資料庫，不檢查預算。只擋讀不懂的檔案 |
| 超出預算 | 不能存檔，也不能測試：`/api/simulate` 與 `/api/estimate` 回 422。畫面顯示「超出預算，無法測試」，不送預估 |
| 目錄沒有的值 | 同超出預算 |
| 移除 | `GET /api/cars/{id}/export`、`POST /api/cars/import`、車庫清單的匯出按鈕 |

「測試」包含即時預估。基準車引用已存版本時不檢查，因為它只是比較對象。

契約 9.3、9.5 已更新。新測試 `backend/tests/test_api_budget_gate.py`、`frontend/tests/car_file.test.tsx` 實作前後端 10 個、前端 27 個失敗。

### 11.1 描述舊行為的測試（使用者同意並套用）

| 測試 | 原因 | 改法 |
| --- | --- | --- |
| `backend/tests/test_api_car_record.py`（18 個） | 匯出匯入端點已移除 | 刪除檔案 |
| `frontend/tests/car_record.test.tsx`（12 個） | 同上 | 刪除檔案 |
| `test_api_design.py::test_a_car_over_budget_can_still_be_estimated` | 現在不能預估 | 刪除，由 `test_api_budget_gate.py` 取代 |
| `store.test.ts`「a car over budget cannot be saved, but is still estimated」 | 同上 | 改名為「can be neither saved nor estimated」，預估呼叫次數由 1 改為 0。已在暫時檔上驗證通過 |

最後一次 `mingw32-make -k test`：後端 1295 個通過（覆蓋率 99%），前端 141 個通過。

瀏覽器實測（真的後端、暫存資料庫、無頭 Edge）：手動與匯入超出預算時預估表消失並顯示「無法測試」；超出預算可以匯出；回到預算內恢復預估；不是車輛設定檔的 JSON 被拒絕；直接呼叫模擬與預估回 422。

