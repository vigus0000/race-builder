# 0001 S2 前置決定（OQ-1、OQ-2、OQ-3）

- 日期：2026-12-03
- 契約版本：v0.1.0 → v0.2.0
- 狀態：CarSpec 的改動（D1、D2、D4 移除欄位）已實作。D3、D4 的物理屬於 S2，D5 於 S2 蒐集資料，D6 於 S3 實作

## 1. 決定

| 編號 | 決定 |
| --- | --- |
| D1 | `power_unit.cylinders` 範圍由 2 到 16 改為 6 到 10 |
| D2 | 前後胎寬一致：`tires.front_width_m`、`tires.rear_width_m` 合併為 `tires.width_m`，範圍 0.20 到 0.55 |
| D3 | 過高轉速要受過熱風險限制（分析見第 3 節） |
| D4 | 缸數越多油耗越高，代價是必須攜帶更多燃油。比賽距離 300 km，燃油量自動計算，移除 `weight.fuel_mass_kg`（見第 4 節） |
| D5 | OQ-2：以公開資料為主；查不到的用估計值，`source` 寫明「估計」與推算方式，逐筆由使用者同意 |
| D6 | OQ-1：新增排除 `livery` 的 `sim_hash` 作為快取鍵。顏色只能在車輛設計時變更 |
| D7 | `frontal_area_m2` 暫時維持玩家輸入，之後隨擬真空氣動力設計一起調整 |

## 2. 相容性

D1 收窄範圍、D2 與 D4 移除欄位，違反 contract.md 第 8 節的「只增不減」。經使用者同意，作為一次性例外處理：

- `schema_version` 維持 1，不寫遷移函式。
- 理由：S2 尚未開始，專案還沒有需要保留的存檔。
- 其他電腦上若有開發資料庫且存過車，需刪除重建。

欄位改變後，所有車的 `spec_hash` 都會不同。

## 3. 轉速能否用過熱風險限制

結論：可以限制一部分，但不能只靠過熱。

### 3.1 過熱有效的原因

引擎廢熱隨排氣量、轉速與增壓上升，摩擦生熱隨轉速上升得更快（活塞平均速度越高，摩擦越大）。高轉速因此需要更多散熱。

### 3.2 只靠過熱的漏洞

| 漏洞 | S2 需要的對策 |
| --- | --- |
| 把 `radiator_area_m2`、`inlet_area_m2` 開到最大就能抵銷 | 散熱器與進氣口必須增加阻力與質量 |
| 溫度需要時間累積，單圈可能還沒超溫就跑完 | 以工作溫度起跑，或重複計算到溫度隨圈數收斂 |
| 理想車手只在高轉速有好處時才用高轉速 | 功率曲線在某個轉速後必須下降，下降點取決於引擎設計 |
| 超轉造成的損壞主要來自機械負荷，不是溫度 | 活塞平均速度計入 `reliability_index` |

### 3.3 活塞平均速度

`Sp = 2 × 行程 × rpm / 60`。下表假設缸徑等於行程，只用來比較趨勢，不是校準值。

| 引擎 | 轉速 rpm | Sp（m/s） |
| --- | --- | --- |
| 6 缸 1.6 L | 15000 | 約 34.9 |
| 10 缸 1.6 L | 15000 | 約 29.4 |
| 6 缸 12 L | 22000 | 約 100 |
| 10 缸 0.5 L | 22000 | 約 29.3 |

排氣量相同時，10 缸的 Sp 比 6 缸低約 16%，在相同 Sp 下轉速可高約 19%。

### 3.4 建議做法

1. 熱：超溫時降功率（警告 `engine_overtemp`、`power_derate`），直接影響圈速。
2. 機械負荷：Sp 越高，`reliability_index` 越低（警告 `reliability_low`）。

兩者使用契約既有的欄位與警告代碼。`reliability_index` 過低時是否有遊戲後果（例如退賽）尚未決定。

## 4. 缸數與油耗

- 缸數越多，摩擦面積越大，摩擦損失與油耗越高。
- 缸數越多也要有好處，否則 6 缸永遠最佳。建議的好處就是第 3.3 節：行程較短，可以轉得更高。

單圈油耗的重量差異很小，因此以比賽距離計算：

1. 模擬器由油耗與 `RACE_DISTANCE_M`（300 km）算出需油量。
2. 起跑燃油量等於需油量，玩家不能設定。油耗越高，車越重。
3. 沒有油箱容量上限，燃油重量就是唯一的代價。

`wind`、`straight`、`corner` 沒有賽道，需油量的算法列為 OQ-12。

## 5. 雜湊（D6）

- `sim_hash`：算法同 contract.md 7.1，序列化前移除 `livery`。
- `runs` 的唯一鍵改用 `sim_hash`。`spec_hash` 保留給存檔識別。
- 命中快取時，回傳前把 `result.spec_hash` 換成請求車輛的值，`SimResult` 欄位不變。
- 之後新增的車體造型欄位如果影響物理，不得放進 `livery`。
- S3 建立 `runs` 時實作。

## 6. 改動的檔案

| 檔案 | 改動 |
| --- | --- |
| `backend/app/schemas/car.py` | D1、D2、D4 |
| `shared/contract.schema.json`、`frontend/src/api/types.ts` | 重新產生 |
| `shared/fixtures/cars/*.json` | `tires` 改用 `width_m`、移除 `fuel_mass_kg`；`sample_low_downforce` 改 10 缸、`sample_high_downforce` 改 6 缸 |
| `backend/tests/test_car_spec.py` | 缸數與胎寬邊界；移除燃油邊界；整數寫法測試改用 `ballast_mass_kg`；新增「已移除欄位被拒絕」 |
| `backend/tests/test_spec_hash.py` | 更新 `EXAMPLE_HASH`；缸數的最小變動改為加 1；整數寫法測試改用 `ballast_mass_kg` |
| `backend/tests/test_api_errors.py` | NaN 與 Infinity 案例改用 `ballast_mass_kg` |
