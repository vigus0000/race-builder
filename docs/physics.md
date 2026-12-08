# 物理模型

物理核心在 `backend/app/sim/`。全部是純函式，同樣的輸入得到位元相同的輸出。單位一律 SI。

入口是 `simulate(car, calibration, test, level, fidelity)`。`level` 為 `L1`（質點）或 `L2`（單軌，預設）；`fidelity` 為 `full`（預設）或 `fast`（第 7 節）。

可調數值全部來自 `calibration` 表，沒有程式內的預設值。數值與出處在 `backend/app/db/calibration_seed.py`，審查紀錄在 `docs/decisions/0003-calibration-values.md`。本文只列公式與用到的鍵。

## 出處代號

| 代號 | 文獻 |
| --- | --- |
| [PAC] | H. B. Pacejka, *Tire and Vehicle Dynamics*（Magic Formula） |
| [MIL] | W. F. Milliken, D. L. Milliken, *Race Car Vehicle Dynamics*, SAE, 1995 |
| [GIL] | T. D. Gillespie, *Fundamentals of Vehicle Dynamics*, SAE, 1992 |
| [KAT] | J. Katz, *Race Car Aerodynamics* |
| [HEY] | J. B. Heywood, *Internal Combustion Engine Fundamentals* |
| [CF] | S. K. Chen, P. F. Flynn, SAE 650733, 1965（引擎摩擦均壓） |
| [INC] | F. P. Incropera, D. P. DeWitt, *Fundamentals of Heat and Mass Transfer*（集總熱容） |
| [本] | 本專案的簡化模型，沒有文獻依據 |

書籍與論文代號指的是該公式的通用形式，撰寫時沒有逐頁核對。標 [本] 的部分是為了遊戲取捨而設計的近似。

## 1. 車重與重心

總質量為各零件質量之和。前軸重量比例 `1 − Σ(m·x)/M`（x 以軸距為單位，0 為前軸），重心高度 `Σ(m·z)/M`。[GIL]

| 零件 | 質量 [本] | 用到的鍵 |
| --- | --- | --- |
| 車手 | 固定 | `mass.driver_kg` |
| 引擎 | 基本值 + 缸數項 + 排氣量項（渦輪另加） | `mass.engine_base_kg`、`mass.engine_per_cylinder_kg`、`mass.engine_per_displacement_kgpm3`、`mass.turbo_kg` |
| ERS | 功率 / 功率密度、容量 / 能量密度 | `ers.motor_power_density_Wpkg`、`ers.battery_energy_density_Jpkg` |
| 單體殼 | 依材料 | `mass.monocoque_carbon_composite_kg`、`mass.monocoque_aluminium_kg`、`mass.monocoque_titanium_kg` |
| 固定件 | 固定 | `mass.gearbox_kg`、`mass.bodywork_floor_kg`、`mass.suspension_kg`、`mass.systems_kg` |
| 散熱器 | 面積 × 面密度 | `cooling.radiator_mass_per_area_kgpm2` |
| 翼 | 面積 × 片數 × 面密度 | `mass.wing_per_area_element_kgpm2` |
| 車輪 | 4 ×（輪圈 + 胎寬 × 係數） | `mass.wheel_kg`、`mass.tyre_per_width_kgpm` |
| 煞車 | 4 ×（碟 + 卡鉗）；碟 `ρ·厚·環形比例·πD²/4` | `brake.carbon_density_kgpm3`、`brake.steel_density_kgpm3`、`brake.disc_thickness_m`、`brake.disc_annulus_fraction`、`brake.caliper_mass_kg` |

車輪與煞車放在兩軸中間（x = 0.5）、高度等於輪胎滾動半徑；配重依 CarSpec。其餘位置：

`position.driver_x_frac`、`position.driver_height_m`、`position.monocoque_x_frac`、`position.monocoque_height_m`、`position.engine_x_frac`、`position.engine_height_m`、`position.ers_motor_x_frac`、`position.ers_motor_height_m`、`position.ers_battery_x_frac`、`position.ers_battery_height_m`、`position.gearbox_x_frac`、`position.gearbox_height_m`、`position.radiator_x_frac`、`position.radiator_height_m`、`position.front_wing_x_frac`、`position.front_wing_height_m`、`position.rear_wing_x_frac`、`position.rear_wing_height_m`、`position.bodywork_x_frac`、`position.bodywork_height_m`、`position.systems_x_frac`、`position.systems_height_m`、`position.fuel_x_frac`、`position.fuel_height_m`、`position.suspension_x_frac`、`position.suspension_pushrod_height_m`、`position.suspension_pullrod_height_m`

## 2. 引擎

| 公式 | 出處 | 用到的鍵 |
| --- | --- | --- |
| 行程 `S = (4·Vc/(π·r²))^(1/3)`，`Vc = Vd/缸數`；活塞平均速度 `Sp = 2·S·rpm/60` | [HEY] | `engine.bore_stroke_ratio` |
| 指示均壓 `imep = imep_na · boost^k · 進氣係數(Sp)` | [本] | `engine.imep_na_Pa`、`engine.boost_exponent` |
| 進氣係數：低速由下限線性升到 1；超過起始活塞速度後 `1 − ((Sp−Sb)/w)²`，有下限 | [本] | `engine.low_speed_piston_speed_mps`、`engine.low_speed_factor`、`engine.breathing_piston_speed_mps`、`engine.breathing_width_mps`、`engine.breathing_floor` |
| 摩擦均壓 `fmep = (a + b·Sp + c·Sp²)·(1 + f·(缸數−6))` | 形式參考 [CF]、[HEY]；缸數項 [本] | `engine.fmep_constant_Pa`、`engine.fmep_linear_Paspm`、`engine.fmep_quadratic_Pas2pm2`、`engine.friction_per_extra_cylinder` |
| 扭力 `T = max(0, imep − fmep)·Vd/(4π)`，功率 `P = T·ω`（四行程） | [HEY] | |
| 熱效率 `η = η_進氣形式·(1 − e·(缸數−6))` | [本] | `engine.efficiency_turbo`、`engine.efficiency_na`、`engine.efficiency_loss_per_extra_cylinder` |
| 起跑燃油 `m = (D / v_ref)·load·P_peak / (η·LHV)`，`D` 為 300000 m（`race`）或 6250 m（`final_lap`） | [本] | `fuel.reference_speed_mps`、`fuel.load_factor`、`fuel.lower_heating_value_Jpkg` |

峰值功率與扭力是內燃機在離合器接合轉速到 `max_rpm` 之間的最大值；`CarSummary.peak_power_W` 另加 ERS 功率。燃油量用內燃機峰值功率，與賽道無關，一次測試內不減少。

## 3. 傳動

引擎轉速 `rpm = v/(2πr)·比·60`，輪上力 `F = T·比·η_t/r`。[GIL] 每個車速取輪上力最大的檔。低於離合器接合轉速（活塞速度等於 `engine.low_speed_piston_speed_mps`）時，以該轉速的扭力輸出（離合器打滑）。超過 `max_rpm` 的檔不可用，因此最高檔的轉速上限也是車速上限。ERS 功率以 `F = P/v` 疊加。

鍵：`drivetrain.efficiency`

## 4. 空力

空氣力 `F = ½ρv²·(係數面積)`。[KAT] 鍵：`environment.air_density_kgpm3`

| 公式 | 出處 | 用到的鍵 |
| --- | --- | --- |
| 翼 `ClA = A·(c0 + c1·角度)·(1 + g·(片數−1))` | 形式參考 [KAT]，係數 [本] | `aero.wing_cl_zero`、`aero.wing_cl_per_deg`、`aero.wing_element_gain` |
| 翼 `CdA = A·cd0 + ki·ClA²/A`（型阻 + 誘導阻力） | [KAT] | `aero.wing_cd_zero`、`aero.wing_induced_factor` |
| 底板 `ClA = (base + per_deg·擴散器角度)·H(h)`，`CdA = ClA/(L/D)` | [本] | `aero.floor_cla_base_m2`、`aero.floor_cla_per_deg_m2`、`aero.floor_lift_to_drag`、`aero.floor_front_fraction` |
| 高度係數 `H = 1 + gain·(h_ref − h)`；低於失速高度後乘上 `1 − loss·(h_s − h)` | 趨勢參考 [KAT] 的接地效應，函數 [本] | `aero.ride_ref_height_m`、`aero.ride_gain_pm`、`aero.ride_stall_height_m`、`aero.ride_stall_loss_pm` |
| 車身、散熱器、進氣口阻力面積 `cd_body·迎風面積 + k_r·A_rad + k_i·A_inlet` | [本] | `aero.body_cd`、`cooling.radiator_drag_coefficient`、`cooling.inlet_drag_coefficient` |

離地高度：前後靜態值的平均，扣掉彈簧壓縮 `Σ(軸下壓力 / (2·彈簧剛度))/2`。下壓力又依高度而定，`H` 在失速高度兩側各為線性，因此有閉式解。阻尼係數目前不影響結果。

## 5. 輪胎

| 公式 | 出處 | 用到的鍵 |
| --- | --- | --- |
| Magic Formula `y = D·sin(C·atan(Bx − E(Bx − atan Bx)))` | [PAC] | `tire.mf_lat_b`、`tire.mf_lat_c`、`tire.mf_lat_e` |
| 峰值力 `D = μ·Fz·(Fz/Fz_ref)^(−n)·exp(−((T−T_opt)/w)²)` | 負荷敏感度 [MIL][PAC]，溫度項 [本] | `tire.load_sensitivity`、`tire.fz_ref_N`、`tire.temp_width_C`、`tire.temp_opt_soft_C`、`tire.temp_opt_medium_C`、`tire.temp_opt_hard_C` |
| `μ = μ_ref·(胎寬/胎寬_ref)^w` | [本] | `tire.mu_ref_soft`、`tire.mu_ref_medium`、`tire.mu_ref_hard`、`tire.width_ref_m`、`tire.width_exponent` |
| 滾動阻力 `C_rr·ΣFz` | [GIL] | `tire.rolling_resistance` |

摩擦圓：已用於側向的力為 `Fy`，縱向可用 `√(D² − Fy²)`。[MIL]

### 輪胎磨耗（L2 單圈）[本]

每一軸的磨耗功 `w = Σ |軸合力|·Δs·m(T) / 圈長`，過熱倍率 `m(T) = 2^(max(0, T − T_opt − 餘裕)/加倍溫差)`。胎壽 `= 配方容量 / w`。

比賽距離 `RACE_DISTANCE_M` 分成 `n + 1` 個等長賽段；停站次數 `n` 取 1 到上限之中兩軸胎壽都撐得到賽段的最小值。單圈代表賽段中段：磨掉的比例 `f = min(1, 賽段/2/胎壽)`，該軸抓地力乘 `1 − δ·f`。胎壽、停站次數與熱迭代一起收斂；停站次數只增不減。只有單圈受影響，直線、彎道與風洞測試用新胎。`L1` 沒有輪胎力，不計磨耗。

停站次數到上限仍撐不到最短賽段時，`x = (最短賽段/胎壽 − 1)/span`，用第 11 節的危險度算該軸輪胎的完好機率。磨耗不造成本圈受損，圈速不含換胎時間。

鍵：`tire.wear_capacity_soft_J`、`tire.wear_capacity_medium_J`、`tire.wear_capacity_hard_J`、`tire.wear_hot_margin_K`、`tire.wear_hot_doubling_K`、`tire.wear_grip_loss`、`reliability.max_pit_stops`、`reliability.tyre_wear_span`

磨耗的值都沒有公開資料可以對照（`docs/decisions/0010-reliability-tyre-wear.md` 第 13 節）。

## 6. 載荷轉移（L2）

| 公式 | 出處 |
| --- | --- |
| `Fz_f = W·wf + DF_f − m·ax·h/L`，`Fz_r = W·(1−wf) + DF_r + m·ax·h/L`；抬起的軸歸零，另一軸承擔全部 | [GIL][MIL] |
| 側向轉移 `ΔF_軸 = m·ay·h·(該軸側傾剛度比例)/輪距`，側傾剛度 `k·t²/2 + ARB` | [MIL] |
| 軸側向力需求按重量分配：前 `m·ay·wf`，後 `m·ay·(1−wf)` | 穩態單軌模型 [GIL] |

賽道坡度把重力分到行進方向；側傾（超高）增加法向力、減少側向需求。[GIL] 現有測試用的賽道都是平的，這兩項沒有自動測試。

## 7. 求解

| 步驟 | 作法 |
| --- | --- |
| 節點限速 | 任一軸的側向能力等於需求時的車速；直線為變速箱上限 |
| 前向掃描 | 驅動（後輪驅動）、阻力、摩擦圓決定最大加速度，中點法積分 `v²` |
| 後向掃描 | 煞車力 `min(前軸可用/前比例, 後軸可用/(1−前比例), 硬體上限)`，與載荷轉移一起求解 |
| 封閉圈 | 由最低限速節點開始，兩向掃描到不再改變 |
| 穩定步長 | 一個步長內不跨過加速度改變正負號的車速：彎中的平衡車速，以及下一檔拉不動時的轉速上限 |
| 最低速 | 1 m/s，避免沒有抓地力的車讓圈時變成無限大 |

準穩態前後掃描是單圈模擬的常見作法 [MIL]；上表的數值細節是 [本]。

**`fast` 精度** [本]：曲率彼此相差不超過 0.002 1/m 的連續路段視為同一段彎或直道，各自切成不超過 25 m 的段，段內的曲率、坡度、側傾與路面倍率取平均。彎道的半徑與總轉角因此不變（均勻地每 25 m 取一段會讓圈速一律偏快 0.5% 到 2.6%）。物理公式與 `full` 相同。`wind`、`straight`、`corner` 沒有賽道，兩種精度結果相同。

鍵：`brake.force_per_diameter_Npm`

## 8. L1 質點

抓地、空力係數（凍結在 50 m/s）、功率、滾阻皆為常數，溫度與電量固定，沒有檔位。解析解（測試用）：

- 煞停距離 `v²/(2μg)`
- 定半徑彎速 `√(μgr)`；有下壓力時 `√(μmgr/(m − μ·½ρ·ClA·r))`
- 忽略滾阻的尾速 `(2P/(ρ·CdA))^(1/3)`

## 9. 熱（L2）

集總熱容 `C·dT/dt = Q − hA·(T − T_amb)`，每段用指數解。[INC] 鍵：`environment.ambient_temp_C`

| 部位 | 吸熱 [本] | 散熱 `hA` [本] | 用到的鍵 |
| --- | --- | --- | --- |
| 引擎 | `k·油門·P_ice/η + 摩擦功率` | `h·max(v, v_min)·A_rad·√(A_inlet/A_ref)` | `engine.coolant_heat_fraction`、`engine.thermal_capacity_JpK`、`cooling.conductance_per_area_speed`、`cooling.inlet_ref_area_m2`、`cooling.min_air_speed_mps` |
| 輪胎（每軸） | `(k·軸合力 + C_rr·軸法向負荷)·v`，後項是滾動阻力消耗的功率 | `base + c·v` | `tire.heat_fraction`、`tire.rolling_resistance`、`tire.thermal_capacity_JpK`、`tire.conductance_base_WpK`、`tire.conductance_per_speed` |
| 煞車碟（前後各一） | 煞車功率分到兩碟，後軸扣掉回收 | `base + c·v` | `brake.carbon_specific_heat_JpkgK`、`brake.steel_specific_heat_JpkgK`、`brake.conductance_base_WpK`、`brake.conductance_per_speed` |

降額（線性、有下限）[本]：

- 引擎超過上限溫度後功率下降：`engine.temp_limit_C`、`engine.derate_slope_pK`、`engine.derate_floor`
- 煞車超過衰退溫度後硬體煞車力下降：`brake.carbon_fade_temp_C`、`brake.steel_fade_temp_C`、`brake.fade_slope_pK`、`brake.fade_floor`

單圈（L2）是暖胎一圈後的計時圈 [本]：

1. 暖胎圈由 `tire.start_temp_C` 開始，以理想車手全力跑一圈。
2. 計時圈的起始胎溫等於暖胎圈結束胎溫，圈內持續變化。
3. 引擎與煞車溫度取重複計時圈的週期解（方程式對溫度線性，可直接解出起點溫度），ERS 也是週期解；暖胎圈使用相同的值。引擎的發熱取每段中點車速的狀態：起點車速在加速段偏低，長路段（`fast`）會因此讀得偏涼。

速度與溫度反覆迭代到變化小於 0.05 K。兩圈的首尾車速都假設相同，暖胎圈沒有蛇行加熱。L1 的溫度固定。

直線與彎道測試從暖車溫度開始：`engine.start_temp_C`、`tire.start_temp_C`、`brake.start_temp_C`。

沒有節溫器，冷卻過大時引擎溫度會很低且沒有代價；引擎也不會燒毀，嚴重超溫時溫度可到數千度。

輪胎警告門檻：`tire.temp_warning_band_C`

## 10. ERS（L2）[本]

煞車時後軸功率回收（不超過 ERS 功率）。單圈採週期策略：一圈用掉的電不超過回收量，不足時全圈等比例降低輸出。直線測試從滿電開始，用完為止。

鍵：`ers.regen_efficiency`

## 11. 可靠度與損壞 [本]

每個部件有閾值與極限。超出量 `x = (量 − 閾值)/(極限 − 閾值)`，危險度

`H(x) = −ln(1 − p) · (e^(k·min(x, 5)) − 1)/(e^k − 1)`（`x ≤ 0` 時為 0）

`p` 是整場停在極限時的失效機率，`k` 決定放大的快慢。把這一圈當作比賽的樣本，部件的危險度是整圈的時間平均 `Σ H(x)·Δt/圈時`，完好機率 `e^(−H)`。`reliability_index` 是各部件完好機率的乘積。

| 部件 | 量 |
| --- | --- |
| `engine_thermal` | 引擎溫度（每段取兩端平均） |
| `engine_mechanical` | 活塞平均速度，按這一圈實際轉速 |
| `tyre_front`、`tyre_rear` | 胎壽對最短賽段（第 5 節的輪胎磨耗） |

鍵：`reliability.engine_temp_threshold_C`、`reliability.engine_temp_limit_C`、`reliability.piston_speed_threshold_mps`、`reliability.piston_speed_limit_mps`、`reliability.hazard_sharpness`、`reliability.failure_at_limit`、`reliability.low_below`

本圈受損只看圈內最大值：任一部件的 `x_max` 超過 1 時，`s = min(1, (x_max − 1)/span)`，引擎功率乘 `1 − s·(1 − 最小功率比)`，`retirement_risk = s`；`s = 1` 時退賽，`reliability_index` 為 0。抓地力不受引擎受損影響。模擬器先跑一圈未受損的車判定，`s > 0` 時再用受損的車跑一次；引擎部件值來自第一次，圈速、溫度、時間序列、胎壽與輪胎部件來自第二次。只有單圈測試計算。

鍵：`reliability.damage_span`、`reliability.min_power_factor`

煞車與變速箱目前不列為部件。轉速上限高過實際換檔轉速之後沒有可靠度代價。這些值沒有公開資料可以對照，是為了讓一般設計可靠、極端設計才損壞而選的（`docs/decisions/0010-reliability-tyre-wear.md`）。

## 12. 定半徑彎道

最高速是能同時滿足側向需求並抵消阻力的最高車速。不足轉向梯度（L2）：在 0.5 與 0.9 倍最高速，用 Magic Formula 反解前後軸滑移角，取 `Δ(α_f − α_r)/Δay`，單位 deg/g。[MIL][GIL] L1 沒有前後軸，固定為 0。

## 範圍檢驗

對象是 `shared/fixtures/cars/example.json`，使用 L2 模型。測試直接讀這張表。

| 項目 | 下限 | 上限 | 量法 | 出處 |
| --- | --- | --- | --- | --- |
| `total_mass_kg` | 750 | 900 | `CarSummary`，油量模式 `final_lap` | F1 最低車重含車手、不含燃油：798 kg https://en.wikipedia.org/wiki/Formula_One_car ；2025 年 800 kg https://www.autosport.com/f1/news/whats-new-in-f1s-2025-regulations/10701985/ |
| `peak_power_W` | 600000 | 850000 | `CarSummary`，含 ERS | Mercedes V6 混合動力 626 到 805 kW https://en.wikipedia.org/wiki/Mercedes_V6_hybrid_Formula_One_power_unit |
| `ay_max_g` | 3.5 | 6.5 | 定半徑彎道，半徑 150 m，`final_lap` | 側向加速度約 6 g（僅依頁面摘要，未逐字核對）https://en.wikipedia.org/wiki/Formula_One_car ；2017 年遙測 6.1 g 以上（僅依搜尋摘要）https://www.thedrive.com/accelerator/8734/2017s-formula-one-cars-are-pulling-1-3gs-more-than-before.md |
| `top_speed_mps` | 94.4 | 114.8 | 直線加速目標 150 m/s 的結束速度，`final_lap`（340 到 413 km/h） | 正賽紀錄 372.5 km/h、排位紀錄 234.9 mph（約 378 km/h）https://www.redbull.com/us-en/how-fast-do-f1-cars-go ；FIA 認證的 F1 陸上速度紀錄 397.483 km/h https://www.guinnessworldrecords.com/world-records/683880-land-speed-record-formula-one ；測試中的單向最高 413.205 km/h（非認證紀錄）https://www.formula1.com/en/latest/article/the-long-read-chasing-400km-h-in-the-worlds-fastest-f1-car.4KJFHbfjaU8GgqUEgsKQeU.4KJFHbfjaU8GgqUEgsKQeU |
| `race_fuel_mass_kg` | 70 | 150 | `CarSummary.fuel_mass_kg`，油量模式 `race`（300 km） | 2014 到 2025 年單場燃油上限 100 到 110 kg https://en.wikipedia.org/wiki/Formula_One_regulations |

上下限相對於公開數字的寬度是撰寫者的判斷。2026-12-03 依使用者要求上調最高速範圍，比照 F1 已知紀錄。資料查詢日期：2026-12-03。

範例車不代表任何真實車輛。本遊戲不套用 FIA 規範，這些範圍只用來確認模型的量級合理。
