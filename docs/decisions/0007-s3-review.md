# 0007 S3 核對後的修正

- 日期：2026-12-04
- 狀態：V1、V2、V3 使用者同意並實作，第 6 節的測試修改已同意並套用。V5 的方案 A 使用者同意並實作（第 8 節）
- 對應：`0006-s3-api.md` 第 14 節

## 1. 回覆

| 編號 | 事項 | 回覆 |
| --- | --- | --- |
| V1 | `main_cost` 的側向 G | 同意改取定半徑彎道 |
| V2 | 範例低下壓力車過熱 | 可以加大散熱 |
| V3 | 熱迭代超過上限沒有標示 | 同意加警告 |
| V4 | auto mode 的理解 | 正確 |
| V5 | 前胎偏冷 | 要處理，並詢問是否因暖胎不足 |
| V6 | 提交 | 修正完成後由使用者手動提交 |

契約改動併入尚未提交的 v0.5.0。

## 2. V1：`Metrics.ay_max_g`

改取 100 m 定半徑彎道（`corner`，`TestParams` 預設值）的 `ay_max_g`。即時預估每輛車多跑一次 `fast` 彎道，同樣進快取。`metrics_from_results(lap, straight_brake, corner)` 多一個參數。`main_cost` 的界線與權重不變。

單圈的 `LapResult.ay_max_g` 不變，仍是全圈最大值。

## 3. V2：範例低下壓力車

| 欄位 | 原值 | 新值 |
| --- | --- | --- |
| `cooling.radiator_area_m2` | 0.6 | 0.8 |
| `cooling.inlet_area_m2` | 0.07 | 0.09 |

在專案外量到（`fast`，三條種子賽道、兩種油量）：退賽風險全部由 0.46 到 1.0 降為 0，引擎最高溫由 136 到 145 °C 降為 105 到 115 °C，可靠度 0.957。

需要「受損車」的測試改為在測試內用原本的散熱值組出同一輛車，斷言不變。

## 4. V3：警告代碼 `not_converged`

單圈熱迭代用完次數上限仍未收斂時，`LapResult.warnings` 加一筆 `not_converged`（`severity` 為 `warn`，`at_s_m` 為 null）。受損車會跑兩次，任一次沒收斂就加，只加一筆。圈速等數值不變。

## 5. V5：前胎偏冷

### 原因

不是暖胎不足。暖胎圈由 90 °C 開始，前胎一路降溫；同一圈重複跑越多次越冷。

範例車（現行模型，`race`）：

| 賽道 | 前軸平均生熱 | 後軸平均生熱 | 前胎穩定溫度 | 後胎穩定溫度 | 直線佔時間 |
| --- | --- | --- | --- | --- | --- |
| `speedway` | 9.0 kW | 23.8 kW | 59 °C | 114 °C | 64% |
| `composite` | 8.4 kW | 21.4 kW | 59 °C | 111 °C | 59% |
| `twisty` | 15.1 kW | 23.7 kW | 89 °C | 125 °C | 32% |

胎熱目前是 `tire.heat_fraction × 軸合力 × 車速`。直線上前軸沒有驅動力也沒有側向力，生熱是 0；後軸有驅動力。兩軸散熱相同，因此前胎的平衡溫度遠低於中性胎的 100 °C。`composite` 計時圈結束時前胎抓地只剩約 86%。

### 建議修法

加入滾動變形生熱：滾動阻力消耗的功率留在胎裡。

`胎熱 = tire.heat_fraction × 軸合力 × 車速 + tire.rolling_resistance × 軸法向負荷 × 車速`

不需要新的校準鍵，但 `tire.heat_fraction` 要由 0.04 改為 0.025。

在專案外用原型量到的範例車（`fast`、`race`）。「穩定」是同一圈重複 30 次後的胎溫：

| 方案 | 賽道 | 圈速 | 前胎 起→終 | 前胎穩定 | 後胎穩定 |
| --- | --- | --- | --- | --- | --- |
| 現行 | `speedway` | 67.22 s | 77 → 68 | 59 | 112 |
| 現行 | `composite` | 67.57 s | 77 → 69 | 58 | 110 |
| 現行 | `twisty` | 61.30 s | 89 → 89 | 88 | 122 |
| **A（建議）係數 0.025** | `speedway` | 66.12 s | 87 → 85 | 82 | 122 |
| A | `composite` | 66.21 s | 83 → 79 | 74 | 111 |
| A | `twisty` | 61.43 s | 88 → 87 | 85 | 110 |
| B 係數 0.03 | `speedway` | 66.08 s | 89 → 88 | 87 | 134 |
| B | `composite` | 65.92 s | 85 → 82 | 78 | 122 |
| B | `twisty` | 60.90 s | 92 → 93 | 94 | 124 |
| C 係數維持 0.04 | `speedway` | 67.16 s | 93 → 94 | 95 | 154 |
| C | `composite` | 66.50 s | 89 → 88 | 86 | 142 |
| C | `twisty` | 62.41 s | 98 → 101 | 106 | 143 |

A 讓前胎抓地由約 77% 回到約 94%（80 °C 時），後胎幾乎不變。前胎仍略低於 100 °C，這是後輪驅動的合理傾向。高下壓力範例車在 A 之下前胎穩定 82 到 113 °C，後胎 137 到 152 °C（現行 48 到 101、128 到 154）。

### 實作 A 需要核准的事（已核准）

1. 校準值：`tire.heat_fraction` 0.04 改 0.025，出處改寫為「估計：」並註明本節的量測。
2. 既有測試 `test_exactly_one_warm_up_lap_comes_first` 用「胎熱係數 0」關掉胎熱。加入滾動生熱後還要把 `tire.rolling_resistance` 一併設 0，斷言不變。
3. 數值改變，`MODEL_SEMVER` 升到 0.3.0。`test_lap_convergence.py` 斷言版本為 0.2.1 的測試要跟著改。

原型下跑既有測試（1220 個）只有第 2 項的測試和一個 `main_cost` 舊斷言失敗，範圍檢驗都通過。實作後要重量 `fast` 誤差。

## 6. V1 影響到的既有測試（已同意並套用）

`test_api_estimate.py` 有 3 個測試斷言舊定義。實作後它們失敗，依規則先回報，經同意後修改：

| 測試 | 原因 | 改法 |
| --- | --- | --- |
| `test_metrics_are_read_from_the_two_results` | `metrics_from_results` 多了 `corner` | 傳入 `corner`，`ay_max_g` 改比對它 |
| `test_the_estimate_matches_fast_simulations` | 同上 | 同上，並檢查彎道也命中快取 |
| `test_removing_wing_costs_braking` | 拆翼的最大代價現在是側向 G（−0.57 g），不是煞車距離（+13.7 m） | 改名為 `test_removing_wing_costs_cornering`，預期 `ay_max_g` |

套用前先在暫存資料夾的複本上跑過，該檔 18 個測試全部通過。

## 7. 測試紀錄

V1 到 V3 的新測試（`test_estimate_corner.py`、`sim/test_not_converged.py`、`test_sample_cars.py`）實作前 15 個失敗、8 個通過（通過的是本來就成立的正常情況）。新版低下壓力車的 `fast` 誤差最大 0.40%，在 `uncertainty_pct` 的 0.9 之內。

## 8. V5 實作結果

使用者同意方案 A。改動：`Vehicle.tyre_heat_W` 加入軸法向負荷項；`tire.heat_fraction` 改 0.025（`0003` 清單同步）；`MODEL_SEMVER` 0.3.0；`test_exactly_one_warm_up_lap_comes_first` 一併把滾動阻力設 0；`test_lap_convergence.py` 的版本斷言改 0.3.0。新測試 `sim/test_front_tyre_heat.py`（5 個）實作前 4 個失敗，`twisty` 那一個本來就通過。

範例車 `full`、`race` 實作後：

| 賽道 | 圈速（原 → 新） | 前胎 起→終 | 後胎最高 |
| --- | --- | --- | --- |
| `speedway` | 67.20 → 66.14 s | 87 → 85 | 113 °C |
| `composite` | 67.51 → 66.16 s | 84 → 80 | 105 °C |
| `twisty` | 61.15 → 61.32 s | 89 → 88 | 104 °C |

量了 61 組單圈（四條賽道、範例車、三台範例車、大翼車、過熱測試車、翼角變化與短賽道）：

- `fast` 誤差：沒有受損最大 0.62%，受損最大 2.64%。`uncertainty_pct` 沿用 0.9 與 2.9。
- 沒有受損的車最多 11 次迭代就收斂。
- 一組沒有收斂：過熱測試車（原低下壓力範例車的散熱值）在跑道形短賽道 `race` 的第一遍，80 次後誤差 0.052 K，門檻 0.05 K。這台車判定退賽，結果帶 `not_converged`。
