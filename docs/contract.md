# contract.md：CarSpec、Track、SimResult 契約

- 版本：v0.8.0，對應 `schema_version = 1`
- 狀態：第 3 節範圍已於 2026-12-03 過目定案（見 `docs/decisions/0001-s2-prerequisites.md`）。CarSpec 的 v0.2.0 改動與 v0.3.0 的模擬輸出欄位（`docs/decisions/0002-s2-sim-outputs.md`）已同步到程式。v0.5.0 的模擬 API 見 `docs/decisions/0006-s3-api.md` 與 `0007-s3-review.md`。v0.6.0 的零件目錄、預算、匯出匯入見 `0008-s4-designer.md`。v0.7.0 的可靠度與 v0.8.0 的輪胎磨耗見 `0010-reliability-tyre-wear.md`
- 範圍：後端 Pydantic v2 模型、JSON 形狀、驗證規則、雜湊規則、版本與遷移、API 信封

這份文件是 S1 的唯一依據。程式與文件不一致時，以這份文件為準，先改文件再改程式。

## 0. 先讀這裡

1. **所有數值範圍都是「輸入驗證界線」，不是校準值。** 界線只負責擋掉不合理的輸入（負質量、0 軸距），刻意放得很寬，讓「非正常」設計能進來。已於 v0.2.0 過目定案。
2. **文中的示範數字只是格式範例，不是真實 F1 數據。** 校準值只放在 `calibration` 資料表，且必須有出處。
3. **質量、重心高度、前後重量分配不是玩家輸入，而是模擬輸出。** 玩家選零件，模擬器由零件算出這些數字（見 3.2 與 5.2）。這與 Agent 開發計劃書的草案不同，差異列在第 10 節。
4. 契約變更必須先改這份文件並提高版本號（第 8 節），不得只改程式。

## 1. 通則

| 項目 | 規則 |
| --- | --- |
| 單位 | SI。欄位名稱必須帶單位後綴，例如 `_m`、`_kg`、`_N`、`_W`、`_J`、`_s`、`_mps` |
| 單位例外 | 角度用度，後綴 `_deg`；引擎轉速用 `_rpm`；溫度用攝氏，後綴 `_C`；加速度可用 `_g`（1 g = 9.80665 m/s²）。除此之外不得出現非 SI 單位 |
| 命名 | JSON 與 Python 一律 `snake_case`。前端型別由 OpenAPI 產生，因此也是 `snake_case` |
| 數字 | 必須是有限值，禁止 `NaN` 與 `Infinity`。JSON 中以 `float` 宣告的欄位，一律以帶小數點的形式輸出（`3.0` 而不是 `3`） |
| 未知欄位 | 拒絕（Pydantic `extra="forbid"`） |
| 預設值 | 契約本身不提供物理欄位的預設值，必須由呼叫端明確給出。唯一例外是第 3 節標示「預設」的欄位 |
| 列舉 | 以小寫字串表示，值只增不減 |
| 版本 | 每份資料帶 `schema_version`（整數） |
| 確定性 | 相同的 CarSpec、Track、參數與 `model_version`，必須得到逐位元相同的 SimResult。結果中不得含時間戳、耗時或隨機值 |

## 2. 資料流與模型一覽

```text
CarSpec ─┐
Track ───┼─► simulate(car, track, test, opts) ─► SimResult ─► 動畫、圖表、預估差值
TestParams┘                                         │
                                                    └─► runs.result_json（快取鍵含 model_version）
```

| 模型 | 方向 | 用途 | 儲存位置 |
| --- | --- | --- | --- |
| `CarSpec` | 輸入 | 玩家設計的一輛車 | `car_versions.spec_json` |
| `Track` | 輸入 | 賽道資料 | `tracks.data_json` |
| `TestParams` | 輸入 | 風洞、直線、彎道的測試參數 | 隨請求傳入 |
| `SimRequest` | 輸入 | `POST /api/simulate` 的請求本文 | 不儲存 |
| `SimResult` | 輸出 | 四種測試的結果，動畫與圖表只讀它 | `runs.result_json` |
| `EstimateResult` | 輸出 | 即時效果預估，含與基準車的差值 | 不儲存 |
| `ErrorBody` | 輸出 | 所有錯誤回應的格式 | 不儲存 |

## 3. CarSpec

### 3.1 結構

`CarSpec` 由 `schema_version`、八個區塊與一個保留欄位組成。六個設計模組與區塊的對應如下：

| 企劃書的設計模組 | CarSpec 區塊 |
| --- | --- |
| 動力單元 | `power_unit` |
| 空力套件 | `aero` |
| 底盤與懸吊 | `chassis` |
| 輪胎與煞車 | `tires`、`brakes` |
| 冷卻與重量 | `cooling`、`weight` |
| 外觀塗裝 | `livery` |

頂層欄位：

| 欄位 | 型別 | 說明 |
| --- | --- | --- |
| `schema_version` | int | 固定為 `1` |
| `power_unit` | object | 見 3.2 |
| `aero` | object | 見 3.3 |
| `chassis` | object | 見 3.4 |
| `tires` | object | 見 3.5 |
| `brakes` | object | 見 3.6 |
| `cooling` | object | 見 3.7 |
| `weight` | object | 見 3.8 |
| `livery` | object | 見 3.9，只影響外觀 |
| `unlocks` | string[] | 保留給「非正常」解鎖項，S1 到 S6 只接受空陣列 |

預算不放在 CarSpec。花費由 `parts_catalog` 與 CarSpec 計算（第 9 節）。

### 3.2 `power_unit`

| 欄位 | 型別 | 單位 | 範圍或列舉 | 說明 |
| --- | --- | --- | --- | --- |
| `cylinders` | int | 個 | 6 到 10 | 缸數。缸數越多油耗越高 |
| `displacement_m3` | float | m³ | 0.0005 到 0.012 | 總排氣量，0.0016 即 1.6 L |
| `aspiration` | enum | | `na`、`turbo` | 自然進氣或渦輪 |
| `boost_ratio` | float | 無因次 | 1.0 到 4.0 | 增壓壓力比，`na` 時必須為 1.0 |
| `max_rpm` | float | rpm | 4000 到 22000 | 轉速上限 |
| `gear_ratios` | float[] | 無因次 | 3 到 10 個，每個 1.0 到 30.0 | 由引擎到驅動輪的總傳動比，含最終傳動，由低檔到高檔嚴格遞減 |
| `ers_capacity_J` | float | J | 0 到 5e7 | 電動輔助的儲能容量，0 代表沒有 ERS |
| `ers_power_W` | float | W | 0 到 1.5e6 | 電動輔助的最大功率 |

### 3.3 `aero`

機翼的子物件 `front_wing` 與 `rear_wing` 結構相同：

| 欄位 | 型別 | 單位 | 範圍 | 說明 |
| --- | --- | --- | --- | --- |
| `elements` | int | 片 | 1 到 5 | 翼片數 |
| `angle_deg` | float | deg | 0 到 45 | 整體攻角 |
| `area_m2` | float | m² | 0.05 到 1.5 | 投影面積 |

`aero` 的其他欄位：

| 欄位 | 型別 | 單位 | 範圍 | 說明 |
| --- | --- | --- | --- | --- |
| `diffuser_angle_deg` | float | deg | 0 到 30 | 擴散器角度 |
| `ride_height_front_m` | float | m | 0.01 到 0.15 | 前離地高度 |
| `ride_height_rear_m` | float | m | 0.01 到 0.20 | 後離地高度 |
| `frontal_area_m2` | float | m² | 0.6 到 2.5 | 車身迎風面積 |

### 3.4 `chassis`

| 欄位 | 型別 | 單位 | 範圍或列舉 | 說明 |
| --- | --- | --- | --- | --- |
| `wheelbase_m` | float | m | 2.0 到 4.5 | 軸距 |
| `track_front_m` | float | m | 1.2 到 2.4 | 前輪距 |
| `track_rear_m` | float | m | 1.2 到 2.4 | 後輪距 |
| `monocoque_material` | enum | | `aluminium`、`carbon_composite`、`titanium` | 單體殼材料，影響質量與剛性 |
| `suspension_type` | enum | | `pushrod`、`pullrod` | 懸吊形式 |
| `spring_rate_front_Npm` | float | N/m | 2e4 到 8e5 | 前彈簧剛度 |
| `spring_rate_rear_Npm` | float | N/m | 2e4 到 8e5 | 後彈簧剛度 |
| `damper_rate_front_Nspm` | float | N·s/m | 1e3 到 5e4 | 前阻尼 |
| `damper_rate_rear_Nspm` | float | N·s/m | 1e3 到 5e4 | 後阻尼 |
| `arb_front_Nm_per_rad` | float | N·m/rad | 0 到 2e5 | 前防傾桿剛度 |
| `arb_rear_Nm_per_rad` | float | N·m/rad | 0 到 2e5 | 後防傾桿剛度 |

L2 單軌模型只用到懸吊的一部分（載荷轉移的前後分配與離地高度變化），其餘欄位先存著，到 L3 才完整使用。

### 3.5 `tires`

| 欄位 | 型別 | 單位 | 範圍或列舉 | 說明 |
| --- | --- | --- | --- | --- |
| `compound` | enum | | `soft`、`medium`、`hard` | 配方，前後共用 |
| `width_m` | float | m | 0.20 到 0.55 | 胎寬，前後一致 |
| `rolling_radius_m` | float | m | 0.25 到 0.45 | 輪胎滾動半徑，與傳動比一起決定車速 |

### 3.6 `brakes`

| 欄位 | 型別 | 單位 | 範圍或列舉 | 說明 |
| --- | --- | --- | --- | --- |
| `disc_diameter_m` | float | m | 0.20 到 0.45 | 煞車碟直徑 |
| `material` | enum | | `steel`、`carbon_carbon` | 煞車碟材質 |
| `bias_front` | float | 無因次 | 0.3 到 0.8 | 前軸煞車力分配比例 |

### 3.7 `cooling`

| 欄位 | 型別 | 單位 | 範圍 | 說明 |
| --- | --- | --- | --- | --- |
| `radiator_area_m2` | float | m² | 0.05 到 1.5 | 散熱器芯面積 |
| `inlet_area_m2` | float | m² | 0.005 到 0.15 | 進氣口面積 |

### 3.8 `weight`

| 欄位 | 型別 | 單位 | 範圍 | 說明 |
| --- | --- | --- | --- | --- |
| `ballast_mass_kg` | float | kg | 0 到 200 | 壓艙配重 |
| `ballast_x_frac` | float | 無因次 | 0 到 1 | 配重位置，0 在前軸、1 在後軸 |
| `ballast_height_m` | float | m | 0.05 到 1.0 | 配重離地高度 |

燃油量不是玩家輸入。模擬器依油耗與比賽距離 `RACE_DISTANCE_M` 自動計算起跑燃油量（S2）。

### 3.9 `livery`

| 欄位 | 型別 | 範圍或列舉 | 說明 |
| --- | --- | --- | --- |
| `primary_color` | string | 符合 `^#[0-9a-f]{6}$` | 主色。輸入允許大寫，驗證後一律轉為小寫 |
| `secondary_color` | string | 同上 | 副色 |
| `pattern` | enum | `solid`、`stripe`、`checker`、`gradient` | 圖案 |
| `number` | int | 0 到 99 | 車號 |

塗裝只能在車輛設計時決定，變更顏色等於儲存新的車輛版本。

車體造型（車鼻、側箱）要等 S6 做 3D 時以新版本增補，v1 沒有這些欄位。造型欄位如果影響物理，不得放進 `livery`。

### 3.10 跨欄位規則

任何一條不成立，驗證就失敗，錯誤路徑指向第一個違規欄位。

| 編號 | 規則 |
| --- | --- |
| C1 | `aspiration` 為 `na` 時，`boost_ratio` 必須等於 1.0；為 `turbo` 時必須大於 1.0 |
| C2 | `gear_ratios` 必須嚴格遞減 |
| C3 | `ers_capacity_J` 為 0 時，`ers_power_W` 必須為 0；大於 0 時，`ers_power_W` 必須大於 0 |
| C4 | `ride_height_front_m` 與 `ride_height_rear_m` 的差不得超過 0.10 m |
| C5 | `track_front_m` 與 `track_rear_m` 都必須小於 `wheelbase_m`（避免明顯荒謬的車體比例） |
| C6 | `unlocks` 在 `schema_version = 1` 只能是空陣列，且元素不得重複 |

### 3.11 範例

下列數字只是格式範例，不是校準值，也不代表任何真實車輛。

```json
{
  "schema_version": 1,
  "power_unit": {
    "cylinders": 6,
    "displacement_m3": 0.0016,
    "aspiration": "turbo",
    "boost_ratio": 3.0,
    "max_rpm": 15000.0,
    "gear_ratios": [12.0, 9.2, 7.4, 6.1, 5.2, 4.5, 4.0, 3.6],
    "ers_capacity_J": 4000000.0,
    "ers_power_W": 120000.0
  },
  "aero": {
    "front_wing": { "elements": 3, "angle_deg": 12.0, "area_m2": 0.45 },
    "rear_wing": { "elements": 2, "angle_deg": 15.0, "area_m2": 0.55 },
    "diffuser_angle_deg": 14.0,
    "ride_height_front_m": 0.03,
    "ride_height_rear_m": 0.07,
    "frontal_area_m2": 1.4
  },
  "chassis": {
    "wheelbase_m": 3.6,
    "track_front_m": 1.6,
    "track_rear_m": 1.55,
    "monocoque_material": "carbon_composite",
    "suspension_type": "pushrod",
    "spring_rate_front_Npm": 200000.0,
    "spring_rate_rear_Npm": 150000.0,
    "damper_rate_front_Nspm": 8000.0,
    "damper_rate_rear_Nspm": 7000.0,
    "arb_front_Nm_per_rad": 30000.0,
    "arb_rear_Nm_per_rad": 20000.0
  },
  "tires": {
    "compound": "medium",
    "width_m": 0.355,
    "rolling_radius_m": 0.33
  },
  "brakes": {
    "disc_diameter_m": 0.3,
    "material": "carbon_carbon",
    "bias_front": 0.58
  },
  "cooling": {
    "radiator_area_m2": 0.4,
    "inlet_area_m2": 0.05
  },
  "weight": {
    "ballast_mass_kg": 0.0,
    "ballast_x_frac": 0.5,
    "ballast_height_m": 0.2
  },
  "livery": {
    "primary_color": "#d4202a",
    "secondary_color": "#111111",
    "pattern": "stripe",
    "number": 7
  },
  "unlocks": []
}
```

## 4. Track

賽道以固定弧長間距的取樣點表示。賽道檔不存「快速版」，快速模式由模擬器自行降採樣：曲率相同的路段各自切成不超過 25 m 的段，彎道的半徑與總轉角不變。

| 欄位 | 型別 | 單位 | 範圍 | 說明 |
| --- | --- | --- | --- | --- |
| `schema_version` | int | | 固定 1 | |
| `slug` | string | | 符合 `^[a-z0-9-]{1,40}$` | 唯一識別，對應 `tracks.slug` |
| `name` | string | | 1 到 60 字 | 顯示名稱 |
| `source` | string | | 不可為空 | 賽道資料的出處，自製賽道寫 `original` |
| `downforce_class` | enum | | `low`、`mid`、`high` | 這條賽道偏好的下壓力等級，起步 3 條各一 |
| `closed` | bool | | | 是否為封閉圈。單圈模擬只接受 `true` |
| `ds_m` | float | m | 0.5 到 5.0 | 取樣間距 |
| `x_m`、`y_m` | float[] | m | | 賽道中心線座標，俯視圖與動畫使用 |
| `curvature_1pm` | float[] | 1/m | 絕對值不超過 0.2 | 帶號曲率，左彎為正 |
| `grade` | float[] | 無因次 | -0.3 到 0.3 | 坡度（升高除以水平距離），上坡為正 |
| `bank_rad` | float[] | rad | -0.5 到 0.5 | 側傾（超高），彎心側較低為正 |
| `friction_scale` | float[] | 無因次 | 0.5 到 1.5 | 路面抓地倍率，1.0 為基準 |
| `sectors` | object[] | | 2 到 5 個 | 分段，每項 `{ "name": string, "start_s_m": float }` |

陣列規則：

- 以上五個陣列長度相同，記為 `n`，且 `n` 至少 20。
- 每個取樣點的弧長為 `s_m[i] = i × ds_m`，賽道總長 `length_m = n × ds_m`（封閉圈）。`s_m` 不存進檔案，由 `ds_m` 推得。
- `sectors` 的 `start_s_m` 嚴格遞增，第一項必須是 0，最後一項必須小於 `length_m`。
- 封閉圈的一致性：曲率沿弧長積分應約等於 ±2π（誤差不超過 0.05 rad），且終點與起點的距離不超過 `ds_m`。違規的賽道檔不得載入。

## 5. 模擬

### 5.1 請求

`POST /api/simulate` 的請求本文為 `SimRequest`：

| 欄位 | 型別 | 說明 |
| --- | --- | --- |
| `car` | CarSpec 或 `{ "car_version_id": int }` | 直接給規格，或引用已存檔的版本 |
| `test_type` | enum | `wind`、`straight`、`corner`、`lap` |
| `fidelity` | enum | 必填。`full` 或 `fast`。`full` 用賽道原始取樣，`fast` 降採樣（第 4 節），兩者物理相同。沒有賽道的測試兩者結果相同 |
| `track_slug` | string 或 null | 預設 null。`lap` 必填，其餘必須為 null |
| `fuel_mode` | enum | `race`（預設）或 `final_lap`。起跑燃油量以完賽 300 km 或最後一圈 6.25 km 計算，由模擬器依引擎規格算出 |
| `params` | object 或 null | 預設 null，即全部使用下表的預設值。依 `test_type` 而定 |

`TestParams`：

| `test_type` | 欄位 | 範圍 | 預設 | 說明 |
| --- | --- | --- | --- | --- |
| `wind` | `speeds_mps` | 1 到 60 個值，每個 5 到 150，嚴格遞增 | 20 到 100，間隔 10 | 掃描的車速 |
| `straight` | `mode` | `accel`、`brake` | `accel` | 加速或煞停 |
| `straight` | `v_start_mps`、`v_end_mps` | 0 到 150 | accel：0 到 83.333；brake：83.333 到 0 | 起訖速度。accel 要求 `v_end > v_start`，brake 要求 `v_end < v_start` |
| `corner` | `radius_m` | 10 到 1000 | 100 | 定半徑迴旋的半徑 |
| `lap` | 無 | | | `params` 必須為 null |

超出預算或零件目錄的車不能模擬（9.3）。

引用版本（`car_version_id`）需要 `X-Player-Id`：缺少或無效回 `bad_request`，版本不存在回 `not_found`，別人的車回 `forbidden`。賽道不存在回 `not_found`。

### 5.2 SimResult 共同欄位

`SimResult` 以 `test_type` 區分四種型態，每種都含下列共同欄位：

| 欄位 | 型別 | 說明 |
| --- | --- | --- |
| `schema_version` | int | 固定 1 |
| `test_type` | enum | `wind`、`straight`、`corner`、`lap` |
| `fidelity` | enum | `full` 或 `fast` |
| `model_version` | string | 格式 `sim-<等級>-<語意版本>+cal.<校準雜湊前 8 碼>`，例如 `sim-L2-0.1.0+cal.1a2b3c4d` |
| `spec_hash` | string | 這輛車的雜湊（第 7 節） |
| `track_slug` | string 或 null | 僅 `lap` 有值 |
| `summary` | CarSummary | 模擬器由零件算出的整車數字 |
| `warnings` | Warning[] | 超溫、降功率等事件 |

`CarSummary`（皆為模擬輸出，不是玩家輸入）：

| 欄位 | 單位 | 說明 |
| --- | --- | --- |
| `total_mass_kg` | kg | 含起跑燃油（自動計算）、配重與車手 |
| `fuel_mass_kg` | kg | 起跑燃油量，不得為負。同一輛車、同一 `fuel_mode` 下四種測試相同，一次測試內不減少 |
| `cg_height_m` | m | 質心高度 |
| `weight_front_frac` | 無因次 | 前軸重量比例，0 到 1 |
| `peak_power_W` | W | 峰值功率（含 ERS 時為合計） |
| `peak_torque_Nm` | N·m | 峰值扭力 |
| `downforce_ref_N` | N | 在參考車速的下壓力 |
| `drag_ref_N` | N | 在參考車速的阻力 |
| `aero_balance_front_frac` | 無因次 | 下壓力在前軸的比例 |

參考車速固定為 `REF_SPEED_MPS = 50.0`。

`Warning`：

| 欄位 | 型別 | 說明 |
| --- | --- | --- |
| `code` | enum | 見附錄 A.3 |
| `at_s_m` | float | 發生位置（弧長），`wind` 為 null |
| `severity` | enum | `info`、`warn`、`critical` |

警告只用代碼，不放自由文字，說明文字由前端依代碼對照。

### 5.3 時間序列 `TimeSeries`

`straight`、`corner`、`lap` 都含一份 `samples`，所有陣列長度相同（記為 `N`，至少 2）：

| 陣列 | 型別 | 單位 | 說明 |
| --- | --- | --- | --- |
| `s_m` | float | m | 弧長，嚴格遞增 |
| `t_s` | float | s | 時間，嚴格遞增，第一項為 0 |
| `x_m`、`y_m` | float | m | 位置。`lap` 取自賽道；`straight` 為沿 x 軸的直線；`corner` 為定半徑圓弧 |
| `v_mps` | float | m/s | 速度，不得為負 |
| `gear` | int | | 檔位，0 為空檔 |
| `rpm` | float | rpm | 引擎轉速 |
| `throttle` | float | 0 到 1 | 油門 |
| `brake` | float | 0 到 1 | 煞車 |
| `ax_g`、`ay_g` | float | g | 縱向與側向加速度 |
| `fz_front_N`、`fz_rear_N` | float | N | 前後軸法向負荷 |
| `tire_temp_front_C`、`tire_temp_rear_C` | float | °C | 輪胎溫度 |
| `engine_temp_C` | float | °C | 引擎溫度 |
| `brake_temp_C` | float | °C | 煞車碟溫度 |
| `ers_soc` | float | 0 到 1 | ERS 電量比例 |
| `drive_state` | int | | 狀態代碼，見附錄 A.4，供動畫著色 |

序列不變量（測試必須檢查）：

- 理想車手不會同時踩油門與煞車：每個取樣點 `throttle × brake = 0`。
- `t_s` 的最後一項等於該測試的耗時（`lap` 即圈速）。
- 所有數值為有限值。

### 5.4 四種結果

**`lap`**

`lap` 是暖胎一圈之後的計時圈。暖胎圈由暖胎起始溫度開始，輪胎溫度帶入計時圈並在圈內持續變化，首尾不必相同；引擎與煞車溫度、ERS 電量是重複計時圈的穩定值。計時圈代表一個賽段中段的一圈：輪胎已磨掉半個賽段，抓地力隨磨耗下降（暖胎圈相同）。其他三種測試用新胎。`lap_time_s`、時間序列與警告只含計時圈（見 `docs/decisions/0005-warmup-lap-composite-track.md`）。

| 欄位 | 單位 | 說明 |
| --- | --- | --- |
| `lap_time_s` | s | 圈速，等於 `samples.t_s` 的最後一項 |
| `sector_times_s` | s | 與賽道 `sectors` 一一對應，總和等於 `lap_time_s`（誤差不超過 1e-9） |
| `v_max_mps`、`v_min_mps` | m/s | 最高與最低速 |
| `ay_max_g` | g | 最大側向加速度 |
| `ax_brake_max_g` | g | 最大煞車減速度（正值） |
| `tire_temp_max_C`、`engine_temp_max_C` | °C | 全圈最高溫 |
| `reliability_index` | 0 到 1 | 跑完 300 km 比賽的機率：各部件完好機率的乘積，1 為最可靠。本圈退賽時為 0。部件是引擎熱、引擎機械、前胎、後胎 |
| `retirement_risk` | 0 到 1 | **本圈受損程度**。引擎溫度或活塞速度的圈內最大值超過極限時大於 0，功率隨之下降（抓地力不受影響）；超過極限甚多時為 1，並發出 `retired`，圈速以最大損壞計算，不應列為有效成績。模擬不擲骰子 |
| `reliability_parts` | object | 各部件整場比賽完好的機率，0 到 1：`engine_thermal`（引擎熱）、`engine_mechanical`（引擎機械）、`tyre_front`、`tyre_rear`（前、後軸輪胎） |
| `tyre_life_front_m`、`tyre_life_rear_m` | m 或 null | 以這一圈的用法，一組胎可跑的距離，大於 0。模型沒有計算磨耗時（`L1`）為 null |
| `pit_stops` | 1 到 3 | 比賽距離（`RACE_DISTANCE_M`）分成 `pit_stops + 1` 個等長賽段；取兩軸胎壽都撐得到賽段的最少次數。3 次仍撐不到時為 3，並影響輪胎部件的完好機率。圈速不含換胎時間 |
| `samples` | TimeSeries | 見 5.3 |

**`straight`**

| 欄位 | 單位 | 說明 |
| --- | --- | --- |
| `mode` | | `accel` 或 `brake` |
| `duration_s` | s | 耗時 |
| `distance_m` | m | 距離 |
| `v_end_mps` | m/s | 結束速度 |
| `samples` | TimeSeries | 見 5.3 |

**`corner`**

| 欄位 | 單位 | 說明 |
| --- | --- | --- |
| `radius_m` | m | 迴旋半徑 |
| `v_max_mps` | m/s | 該半徑下的最高通過速度 |
| `ay_max_g` | g | 最大側向加速度 |
| `balance` | enum | `understeer`、`neutral`、`oversteer` |
| `understeer_gradient_deg_per_g` | deg/g | 不足轉向梯度，正為不足 |
| `samples` | TimeSeries | 見 5.3 |

`balance` 的判定：梯度絕對值小於 0.05 deg/g 為 `neutral`，門檻是初始值。

**`wind`**

| 欄位 | 單位 | 說明 |
| --- | --- | --- |
| `speed_mps` | m/s | 掃描的車速，長度為 `M` |
| `downforce_N` | N | 各車速的下壓力 |
| `drag_N` | N | 各車速的阻力 |
| `balance_front_frac` | 無因次 | 各車速的前軸下壓力比例 |
| `lift_drag_ratio` | 無因次 | 下壓力除以阻力 |

`wind` 沒有 `samples`，上述陣列長度皆為 `M`。

## 6. 即時預估

`POST /api/estimate` 使用 `fast` 精度，回傳目前車與基準車的差值。

請求：

| 欄位 | 型別 | 說明 |
| --- | --- | --- |
| `car` | CarSpec | 目前的設計 |
| `base` | CarSpec、`{ "car_version_id": int }` 或 null | 基準車。預設 null，即範例車。引用版本的規則同 5.1 |
| `track_slug` | string | 用來預估圈速的賽道 |

回應 `EstimateResult`：

| 欄位 | 型別 | 說明 |
| --- | --- | --- |
| `fidelity` | string | 固定 `fast` |
| `model_version` | string | 與 SimResult 相同格式 |
| `current` | Metrics | 目前車的指標 |
| `base` | Metrics | 基準車的指標 |
| `delta` | Metrics | `current − base`，逐欄相減 |
| `uncertainty_pct` | float | 預估圈速的誤差範圍（百分比），由 fast 與 full 的實測差距統計而來。目前車與基準車都沒有受損時為 0.9；任一台的 `fast` 單圈 `retirement_risk > 0` 時為 2.9 |
| `main_cost` | string 或 null | 這項改動的主要代價，值為指標欄位名稱，例如 `v_max_mps`。規則見下文 |

估計一律使用 `fuel_mode = race`。指標來自 `fast` 單圈、`fast` 300→0 煞停與 `fast` 100 m 定半徑彎道，並使用同一份快取。

**`main_cost`**

只看下表五個指標。惡化量是 `delta` 往惡化方向的大小；改善不計，也不抵銷其他指標的惡化。

| 指標 | 惡化方向 | 單項界線 | 權重 |
| --- | --- | --- | --- |
| `v_max_mps` | 變小 | 1.0 m/s | 1.0 |
| `ay_max_g` | 變小 | 0.05 g | 1.0 |
| `brake_dist_300_0_m` | 變大 | 2.0 m | 1.0 |
| `engine_temp_max_C` | 變大 | 3 °C | 0.5 |
| `reliability_index` | 變小 | 0.02 | 1.5 |

1. 加權分數 = 權重 × 惡化量 ÷ 單項界線。
2. 有指標的惡化量**超過**單項界線時，在超過的指標中取分數最高者。
3. 沒有任何一項超過，但所有惡化指標的分數總和**達到**加權界線 2.0 時，取分數最高者。
4. 其餘情況為 null。
5. 分數相同時取表中較前面的指標。

界線與權重是遊戲設定，不屬於 `calibration`。圈速是整體結果；下壓力、阻力、質量、功率是原因；胎溫高低都可能不好，因此都不列入。

`Metrics`：

| 欄位 | 單位 | 來源 |
| --- | --- | --- |
| `lap_time_s` | s | 單圈 |
| `v_max_mps` | m/s | 單圈 |
| `ay_max_g` | g | 定半徑彎道（半徑 100 m）。不取單圈最大值：那可能出現在全油門的快彎，反映車速而不是抓地力 |
| `brake_dist_300_0_m` | m | 直線煞停（300 km/h 煞到 0，即 83.333 m/s） |
| `tire_temp_max_C` | °C | 單圈 |
| `engine_temp_max_C` | °C | 單圈 |
| `reliability_index` | 0 到 1 | 單圈 |
| `downforce_ref_N` | N | `CarSummary` |
| `drag_ref_N` | N | `CarSummary` |
| `total_mass_kg` | kg | `CarSummary` |
| `peak_power_W` | W | `CarSummary` |

「預估與實測的差距」由同一個函式 `metrics_from_results(lap, straight_brake, corner)` 從完整測試的 SimResult 算出 `Metrics`，再與 `current` 比較，因此兩者欄位一定一致。

參數掃描（拖動滑桿後的最佳區間曲線）建議使用 `POST /api/estimate/sweep`，但目前不在 S3 的 API 表中，列入第 11 節的待決事項。

## 7. 雜湊與快取

### 7.1 `spec_hash`

由**後端**計算，前端不得自算（JavaScript 與 Python 的浮點數字串化不同）。步驟：

1. 遷移到目前版本，再以 Pydantic 驗證。
2. `model_dump(mode="json")`。
3. 把 `-0.0` 轉為 `0.0`。顏色已在驗證時轉為小寫。
4. 以 `json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)` 序列化，編碼為 UTF-8。
5. 取 SHA-256，輸出小寫十六進位。

`spec_hash` 涵蓋全部欄位，包含 `livery`，用於識別存檔。快取鍵改用 `sim_hash`（7.3）。

### 7.2 快取鍵

`runs` 的唯一鍵為 `(sim_hash, track_id, test_type, fidelity, model_version, scenario_hash)`，其中 `model_version` 內含校準雜湊前 8 碼，因此：

- **任何會改變數值輸出的程式變更，必須提高 `model_version` 的語意版本。**
- **校準資料表有任何異動，`model_version` 會自動改變**，舊快取不會被誤用。
- `scenario_hash` 是正規化 JSON（`fuel_mode`、補齊預設值的 `params`、賽道資料的雜湊或 null）的 SHA-256。省略參數與明寫預設值是同一筆快取；賽道資料一改，舊結果就不會被命中。
- 風洞、直線與彎道的結果也存入 `runs`，其 `track_id` 使用保留賽道 `__none__`（S3 的 migration 預先插入）。

### 7.3 `sim_hash`

只用於快取，S3 實作。步驟與 7.1 相同，但在序列化前移除 `livery`。

命中快取時不呼叫模擬器，回傳前把 `result.spec_hash` 換成請求車輛的 `spec_hash`。

### 7.4 資料表與種子資料

| 資料表 | 欄位 |
| --- | --- |
| `tracks` | `id`、`slug`（唯一）、`data_json`（Track 的 JSON；只有保留賽道 `__none__` 是 NULL） |
| `runs` | `id`（即 `run_id`）、`sim_hash`、`track_id`、`test_type`、`fidelity`、`model_version`、`scenario_hash`、`result_json` |

應用程式啟動時，在 migration 之後以版控中的檔案覆寫校準值與三條種子賽道（`shared/fixtures/tracks/` 的 `speedway`、`composite`、`twisty`）。直接改資料庫的值會在下次啟動時被蓋回。

## 8. 版本與遷移

| 規則 | 說明 |
| --- | --- |
| 只增不減 | 新版本只能新增欄位且必須有預設值，或放寬範圍；不得刪除或改名欄位 |
| 遷移函式 | 每個版本差距對應一個純函式 `migrate_vN_to_vM(dict) -> dict`，放在 `schemas/migrations.py` |
| 存檔不改寫 | `car_versions` 為 append-only，舊版資料原樣保留，載入時才遷移 |
| 版本號 | 文件版本用語意版本（本文 v0.8.0）。`schema_version` 只在欄位結構變動時加 1 |
| 變更流程 | 先在 `docs/decisions/` 寫提案，更新本文件，再改程式與 fixtures，最後跑全部契約測試 |

一次性例外：v0.7.0 在 `LapResult` 新增沒有預設值的 `reliability_parts`。`runs` 只是可重算的快取，不遷移：舊紀錄不會再被快取命中（`model_version` 已改），直接讀取時回 `not_found`。

一次性例外：v0.8.0 在 `LapResult` 新增沒有預設值的 `tyre_life_front_m`、`tyre_life_rear_m`、`pit_stops` 與兩個輪胎部件。處理方式與 v0.7.0 相同。

一次性例外：v0.3.0 在 `CarSummary` 與 `LapResult` 新增沒有預設值的輸出欄位。當時還沒有儲存任何模擬結果，因此不需要遷移（使用者已於 2026-12-03 確認）。

一次性例外：v0.2.0 收窄 `cylinders` 範圍、把前後胎寬合併為 `tires.width_m`，並移除 `weight.fuel_mass_kg`。當時 S2 尚未開始，沒有需要保留的存檔，因此 `schema_version` 維持 1，不寫遷移函式。

## 9. API 信封與錯誤

### 9.1 `POST /api/simulate` 回應

| 欄位 | 型別 | 說明 |
| --- | --- | --- |
| `run_id` | int | `runs.id` |
| `cached` | bool | 是否命中快取 |
| `elapsed_ms` | float | 耗時。放在信封而不是 SimResult，以維持結果的確定性 |
| `result` | SimResult | 第 5 節 |

### 9.2 錯誤

所有錯誤回應使用同一種形狀：

```json
{
  "error": {
    "code": "validation_error",
    "message": "請求內容不符合契約",
    "details": [
      { "path": "power_unit.boost_ratio", "reason": "aspiration 為 na 時必須等於 1.0" }
    ]
  }
}
```

| `code` | HTTP | 說明 |
| --- | --- | --- |
| `validation_error` | 422 | 欄位或跨欄位規則不符。`details` 的 `path` 以點號連接，陣列索引用方括號 |
| `not_found` | 404 | 車、版本、賽道或零件不存在 |
| `forbidden` | 403 | 嘗試存取不屬於該玩家的資源 |
| `conflict` | 409 | 違反唯一性或附加限制 |
| `bad_request` | 400 | 缺少 `X-Player-Id` 標頭等 |
| `internal_error` | 500 | 未預期的錯誤，不洩漏內部細節 |

### 9.3 預算與零件目錄

`parts_catalog` 的列分三種，`key` 以 CarSpec 欄位的 JSON 路徑開頭。

| 種類 | `key` | `min_value`、`max_value` | 花費 |
| --- | --- | --- | --- |
| 範圍 | 欄位路徑，例如 `aero.front_wing.angle_deg` | 有 | 在 `min_value` 為 0，線性增加到 `max_value` 的 `cost` |
| 選項 | `路徑=值`，每個選項一列，例如 `tires.compound=soft` | 無 | 選中那一列的 `cost` |
| 自由 | 欄位路徑（只用於兩個顏色欄位） | 無 | 固定 `cost` |

- 範圍列的 `min_value`、`max_value` 是「玩家可調範圍」，不得超出第 3 節的驗證範圍；目前一律等於驗證範圍。
- 除 `schema_version`、`unlocks`、`power_unit.gear_ratios` 外，每個欄位都有列。沒有列的欄位不花費、不能在設計器調整。
- 目錄與預算上限是遊戲設定，不屬於 `calibration`。放在版控中，每次啟動時整張表覆寫。

花費：

1. 依路徑加總各欄位花費。
2. 範圍列的值超出 `min_value` 到 `max_value`，或選項沒有對應的列，該欄位為「無效」，不計花費。
3. `總花費 − 上限 > 1e-6` 為超出預算；剛好等於上限不算超出。

前後端各自計算，共用 `shared/fixtures/budget.json` 的案例。

**存檔與測試驗證**：下列請求在 CarSpec 驗證通過後檢查目錄與預算，不通過回 `validation_error`，不寫入、不模擬。有無效欄位時 `details` 每個欄位一筆；超出預算時另有一筆 `budget`。

| 請求 | 檢查的車 | `details[].path` |
| --- | --- | --- |
| `POST /api/cars/{id}/versions` | 本文 | 欄位路徑或 `budget` |
| `POST /api/simulate` | `car`（直接給的規格或引用的版本） | 前面加 `car.` |
| `POST /api/estimate` | `car`，以及直接給完整規格的 `base` | 前面加 `car.` 或 `base.` |

引用版本的 `base` 只是比較對象，不檢查。超出預算的車不能測試，命中快取也一樣。

### 9.4 讀取端點

| 端點 | 回應 |
| --- | --- |
| `GET /api/tracks` | `TrackSummary[]`：`slug`、`name`、`source`、`downforce_class`、`closed`、`length_m`。不含 `__none__` |
| `GET /api/tracks/{slug}` | `Track`。不存在或 `__none__` 回 `not_found` |
| `GET /api/runs/{id}` | `RunRecord`：`run_id`、`result`。不檢查玩家；`result` 不含完整車輛規格。以舊版契約存下、欄位不符的結果回 `not_found` |
| `GET /api/parts` | `Part[]`：`key`、`min_value`、`max_value`、`cost`（9.3），依 `key` 排序 |
| `GET /api/design` | `DesignSetup`：`budget_limit`（預算上限）、`default_car`（範例車，設計器的起點） |

### 9.5 車輛設定檔

沒有登入機制。玩家以 JSON 檔保存與搬移車輛設定。匯出匯入在前端完成，沒有端點。

| 欄位 | 型別 | 說明 |
| --- | --- | --- |
| `format` | string | 固定 `racebuilder.car` |
| `format_version` | int | 固定 1 |
| `name` | string | 車名 |
| `car` | CarSpec | 匯出當下畫面上的設計，包含尚未存檔的改動 |

- 匯出不需要玩家，超出預算也可以匯出。
- 匯入把 `car` 載入設計器，不寫入資料庫，不檢查預算。它不屬於任何已存的車，基準車回到範例車。
- 匯入只檢查檔案結構：`format`、`format_version`，以及 `car` 的欄位與型別和 CarSpec 一致。數值範圍、跨欄位規則與預算在測試或存檔時由伺服器檢查。

## 10. 與 Agent 開發計劃書草案的差異

Agent 開發計劃書第 4 節的 TypeScript 草案是早期版本，與本文件衝突時以本文件為準。

| 項目 | 草案 | 本文件 | 原因 |
| --- | --- | --- | --- |
| 命名 | camelCase | snake_case | 後端是 Python，型別由 OpenAPI 產生 |
| 質量、重心、前軸重量比 | CarSpec 輸入 | `CarSummary` 輸出 | 由零件算出才有取捨，也避免玩家直接填數字 |
| `budget` | 在 CarSpec 內 | 移出 | 花費是零件目錄與規格的衍生值，不是設計本身 |
| 輪胎 | 單一 `width_m` | 單一 `width_m`，加滾動半徑 | v0.2.0 起前後胎寬一致；滾動半徑影響車速 |
| 離地高度 | 單一值 | 前後各一 | 傾角（rake）影響空力 |
| 配重 | 無 | `weight` 區塊含位置與高度 | 企劃書列有壓艙配重 |
| 解鎖項 | 無 | 保留 `unlocks` | 給風扇車、六輪等 |
| 引擎 | `engine: string` | `cylinders`、`aspiration`、`boost_ratio` 等 | 字串無法驗證與模擬 |
| 運行位置 | Web Worker | Python 後端 | 依 Vibe 開發計畫書的決定 |

## 11. 待決事項

| 編號 | 問題 | 建議 | 影響階段 |
| --- | --- | --- | --- |
| OQ-1 | 只改顏色是否要讓物理快取失效？ | **已決定：** 否，快取鍵用 `sim_hash`（7.3） | S3 |
| OQ-2 | 零件質量如何來？ | **已決定：** `calibration` 提供各零件的質量、材料密度與位置，模擬器加總。以公開資料為主；查不到的用估計值，`source` 寫明「估計」與推算方式，逐筆同意 | S2 |
| OQ-3 | 第 3 節各範圍是否過寬或過窄？ | **已決定：** 缸數 6 到 10、前後胎寬一致，其餘維持 | S1、S2 |
| OQ-4 | 預算花費規則 | **已實作：** 9.3。花費數值是遊戲設定，試玩後調整 | S4 |
| OQ-5 | 是否提供 `POST /api/estimate/sweep`？ | **已決定：** S3 不做，記在 `docs/ideas.md` | S4 以後 |
| OQ-6 | 賽道資料的來源 | **已完成：** 3 條自製，`source` 為 `original` | S3 |
| OQ-7 | `fast` 與 `full` 圈速差的門檻（目前採 2%）是否合理？ | **已決定：** 2% 門檻只適用於沒有受損的車（S3 實測最大 0.62%）。受損車實測最大 2.64%，見 OQ-13 | S3 |
| OQ-8 | 單圈 SimResult 的大小（取樣點數乘上 19 條陣列） | S3 量測：三條種子賽道的 `full` 約 200 到 280 KB，`fast` 約 36 到 49 KB。暫不處理 | S5 |
| OQ-9 | 缸數增加使油耗上升。比賽距離是多少，燃油如何決定？ | **已決定：** 比賽距離 300 km，燃油量自動計算，玩家不能設定 | S2 |
| OQ-10 | `frontal_area_m2` 越小越好，沒有代價 | **已決定：** 暫時維持玩家輸入，之後隨擬真空氣動力設計一起調整 | S2 以後 |
| OQ-11 | 高轉速以過熱與 `reliability_index` 限制。可靠度過低是否有遊戲後果？ | **已決定：** 車輛受損，影響速度、抓地力等指標，並有退賽風險。欄位見 `docs/decisions/0002-s2-sim-outputs.md` | S2、S4 |
| OQ-12 | `wind`、`straight`、`corner` 沒有賽道，起跑燃油量以什麼計算？ | **已決定：** 依引擎規格自動計算，二選一：完賽 300 km 或最後一圈（預設 6.25 km）。欄位同上 | S2 |
| OQ-13 | 受損車輛（`retirement_risk > 0`）的 `fast` 誤差超過 2%，`uncertainty_pct` 要怎麼回報？ | **已決定：** 依車況回報兩個值（第 6 節） | S3、S4 |

## 12. 契約測試要求

S1 必須讓下列測試全部通過，且之後每個階段都不得讓它們失敗。fixtures 放在 `shared/fixtures/`，前後端共用。

| 測試 | 內容 |
| --- | --- |
| 範例通過 | 3.11 的範例通過驗證；範例車三輛全部通過 |
| 未知欄位 | 多一個欄位就被拒絕 |
| 邊界 | 每個範圍欄位的最小值與最大值通過，略低與略高被拒絕 |
| 跨欄位 | C1 到 C6 各有一個通過與一個失敗的案例 |
| 列舉 | 非法列舉值被拒絕 |
| 型別 | `NaN`、`Infinity`、字串數字被拒絕 |
| 顏色 | 大寫色碼轉為小寫；非 `#rrggbb` 被拒絕 |
| 雜湊穩定 | 鍵順序、空白、`-0.0`、整數與浮點寫法不同的等價輸入，雜湊相同 |
| 雜湊敏感 | 任一欄位改一個最小單位，雜湊就不同 |
| 往返 | 存入 `car_versions` 再讀出，驗證後雜湊不變 |
| Schema 快照 | 匯出的 JSON Schema 與提交的 `contract.schema.json` 一致，不一致即失敗 |
| 型別同步 | `make gen-types` 後前端型別無差異 |
| 遷移 | 預留 v0 到 v1 的遷移測試骨架，目前只有恆等案例 |
| 錯誤格式 | 每個 `code` 都有一個案例，且符合 9.2 的形狀 |
| 賽道 | 第 4 節的陣列長度、封閉性與分段規則各有通過與失敗案例 |
| SimResult 不變量 | 5.3 的序列不變量，用手寫的假 SimResult 驗證 |

## 附錄 A：列舉與代碼

### A.1 CarSpec 列舉

| 欄位 | 值 |
| --- | --- |
| `aspiration` | `na`、`turbo` |
| `monocoque_material` | `aluminium`、`carbon_composite`、`titanium` |
| `suspension_type` | `pushrod`、`pullrod` |
| `compound` | `soft`、`medium`、`hard` |
| `brakes.material` | `steel`、`carbon_carbon` |
| `livery.pattern` | `solid`、`stripe`、`checker`、`gradient` |

### A.2 其他列舉

| 名稱 | 值 |
| --- | --- |
| `test_type` | `wind`、`straight`、`corner`、`lap` |
| `fidelity` | `full`、`fast` |
| `downforce_class` | `low`、`mid`、`high` |
| `balance` | `understeer`、`neutral`、`oversteer` |
| `severity` | `info`、`warn`、`critical` |

### A.3 警告代碼

| 代碼 | 意義 |
| --- | --- |
| `engine_overtemp` | 引擎超溫；超過引擎溫度極限時嚴重度為 `critical` |
| `tire_overtemp` | 輪胎過熱 |
| `tire_cold` | 輪胎溫度過低，抓地力下降 |
| `brake_fade` | 煞車熱衰退 |
| `power_derate` | 因超溫而降功率 |
| `ers_depleted` | ERS 電量耗盡 |
| `traction_limited` | 出彎時牽引力受限 |
| `reliability_low` | 完賽機率低於警告門檻 |
| `vehicle_damage` | 車輛本圈受損，功率下降（僅 `lap`） |
| `retired` | 本圈退賽（受損程度為 1），嚴重度 `critical`（僅 `lap`） |
| `tyre_wear` | 某一軸停站 3 次仍撐不到一個賽段（75 km），嚴重度 `warn`，`at_s_m` 為 null（僅 `lap`） |
| `not_converged` | 熱迭代用完次數上限仍未收斂，結果僅供參考。嚴重度 `warn`，`at_s_m` 為 null，一個結果最多一筆（僅 `lap`） |

### A.4 `drive_state` 代碼

| 值 | 名稱 | 動畫著色 |
| --- | --- | --- |
| 0 | `coast` | 灰 |
| 1 | `accelerate` | 綠 |
| 2 | `brake` | 紅 |
| 3 | `limit` | 黃，表示已達抓地極限（接近滑移） |

### A.5 常數

| 名稱 | 值 | 說明 |
| --- | --- | --- |
| `G` | 9.80665 m/s² | 標準重力 |
| `REF_SPEED_MPS` | 50.0 m/s | 下壓力與阻力的參考車速 |
| `V_300KPH_MPS` | 83.333 m/s | 300 km/h |
| `RACE_DISTANCE_M` | 300000 m | 比賽距離：起跑燃油量與停站次數用，遊戲設定值 |
| `FINAL_LAP_DISTANCE_M` | 6250 m | `fuel_mode` 為 `final_lap` 時的距離，遊戲設定值 |
| 空氣密度等環境常數 | 見 `calibration` | 不在契約內，需有出處 |
