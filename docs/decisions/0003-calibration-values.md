# 0003 校準值清單（OQ-2）

- 日期：2026-12-03
- 狀態：2026-12-03 使用者同意清單，已寫入 `backend/app/db/calibration_seed.py`
- 共 136 筆：公開資料 5、估計 125、遊戲設定 6

「估計」是撰寫者依量級判斷並調整到範例車落在合理範圍的數值，不是量測資料。引用網址的估計值，網址只支持推算所用的原始數字。

公式只列出理解各數值所需的部分，完整公式與出處在實作時寫入 `docs/physics.md`。實作時如果需要增減鍵，會再請使用者確認。

## 1. 環境

| 鍵 | 值 | 單位 | 出處 |
| --- | --- | --- | --- |
| `environment.air_density_kgpm3` | 1.225 | kg/m^3 | 公開資料：海平面 15 °C 標準大氣密度 https://en.wikipedia.org/wiki/Density_of_air |
| `environment.ambient_temp_C` | 25 | degC | 遊戲設定：固定的測試氣溫 |

## 2. 引擎功率與摩擦

每缸容積 `Vc = 排氣量 / 缸數`，行程 `S = (4·Vc / (π·r²))^(1/3)`，活塞平均速度 `Sp = 2·S·rpm/60`。指示均壓 `imep = imep_na · boost^k · 進氣係數(Sp)`，摩擦均壓 `fmep = (a + b·Sp + c·Sp²)·(1 + f·(缸數−6))`，扭力 `T = (imep − fmep)·Vd/(4π)`。進氣係數在低速由 `low_speed_factor` 線性升到 1，超過 `breathing_piston_speed` 後為 `1 − ((Sp − Sp_b)/width)²`，下限 `breathing_floor`。

| 鍵 | 值 | 單位 | 出處 |
| --- | --- | --- | --- |
| `engine.bore_stroke_ratio` | 1.51 | - | 公開資料：1.6 L V6 缸徑 80 mm、行程 53 mm https://www.thedrive.com/news/heres-how-f1-engines-make-1000-hp-from-just-1-6-liters |
| `engine.imep_na_Pa` | 1.8e+06 | Pa | 估計：使自然進氣淨均壓約 15 bar、範例車內燃機約 640 kW |
| `engine.boost_exponent` | 0.67 | - | 估計：增壓比 3 時指示均壓約為自然進氣的 2.1 倍，反映中冷與爆震限制 |
| `engine.breathing_piston_speed_mps` | 22 | m/s | 估計：進氣開始受限的活塞速度，約等於 53 mm 行程的 12500 rpm |
| `engine.breathing_width_mps` | 20 | m/s | 估計：超過後進氣效率下降的寬度，讓功率在高轉速回落 |
| `engine.breathing_floor` | 0.2 | - | 估計：進氣係數下限，避免極端轉速出現負的指示功 |
| `engine.low_speed_piston_speed_mps` | 10 | m/s | 估計：低於此活塞速度時增壓與進氣不足 |
| `engine.low_speed_factor` | 0.6 | - | 估計：靜止附近增壓與充填不足，進氣係數取六成 |
| `engine.fmep_constant_Pa` | 100000 | Pa | 估計：Chen–Flynn 型摩擦式的常數項，取一般量級 1 bar |
| `engine.fmep_linear_Paspm` | 5000 | Pa/(m/s) | 估計：摩擦式一次項，使 Sp 22 m/s 時總摩擦約 2.8 bar |
| `engine.fmep_quadratic_Pas2pm2` | 150 | Pa/(m/s)^2 | 估計：摩擦式二次項，使高轉速摩擦快速上升 |
| `engine.friction_per_extra_cylinder` | 0.05 | - | 估計：超過 6 缸時每缸摩擦增加 5%，反映摩擦面積（D4） |

## 3. 效率與燃油

每公尺油耗與賽道無關：`m_fuel = D / v_ref · load · P_ice,peak / (η · LHV)`，`η = η_進氣形式 · (1 − e·(缸數−6))`。

| 鍵 | 值 | 單位 | 出處 |
| --- | --- | --- | --- |
| `engine.efficiency_turbo` | 0.46 | - | 估計：介於 2014 年的 44% 與 2017 年台架 50% 之間 https://www.motorsport.com/f1/news/mercedes-f1-engine-hits-new-benchmark-on-dyno-952330/ |
| `engine.efficiency_na` | 0.29 | - | 公開資料：自然進氣 V8 時期峰值熱效率 29% https://www.motorsport.com/f1/news/mercedes-f1-engine-hits-new-benchmark-on-dyno-952330/ |
| `engine.efficiency_loss_per_extra_cylinder` | 0.025 | - | 估計：超過 6 缸時每缸效率相對下降 2.5%（D4） |
| `fuel.lower_heating_value_Jpkg` | 4.34e+07 | J/kg | 公開資料：一般汽油低位熱值 43.4 MJ/kg https://www.engineeringtoolbox.com/fossil-fuels-energy-content-d_1298.html |
| `fuel.reference_speed_mps` | 58 | m/s | 估計：比賽平均車速約 210 km/h |
| `fuel.load_factor` | 0.6 | - | 估計：全程平均輸出約為內燃機峰值功率的 60% |

## 4. 電動輔助

| 鍵 | 值 | 單位 | 出處 |
| --- | --- | --- | --- |
| `ers.battery_energy_density_Jpkg` | 200000 | J/kg | 估計：可用 4 MJ 除以電池最低 20 kg https://mercedesamgf1.com/f1-w15-2024-technical-specifications |
| `ers.motor_power_density_Wpkg` | 7000 | W/kg | 估計：120 kW 馬達假設約 17 kg；公開的最低重量說法不一，未能核實 |
| `ers.regen_efficiency` | 0.7 | - | 估計：煞車能量回收到電池的整體效率 |

## 5. 引擎熱與冷卻

冷卻液吸熱 `Q = k·P_輸出/η + 摩擦功率`。散熱 `hA = h·max(v, v_min)·A_rad·sqrt(A_inlet/A_ref)`。超過溫度上限後功率係數 `max(floor, 1 − slope·ΔT)`。

| 鍵 | 值 | 單位 | 出處 |
| --- | --- | --- | --- |
| `engine.coolant_heat_fraction` | 0.15 | - | 估計：燃料能量進入冷卻系統的比例，排氣帶走的不計 |
| `engine.thermal_capacity_JpK` | 88000 | J/K | 估計：約 100 kg 金屬加 10 kg 冷卻液的熱容 |
| `engine.start_temp_C` | 90 | degC | 估計：暖車後的起始溫度，直線測試使用 |
| `engine.temp_limit_C` | 130 | degC | 估計：假設高於正常工作溫度約 20 K 後需降功率 |
| `engine.derate_slope_pK` | 0.02 | 1/K | 估計：每超過 1 K 功率減 2% |
| `engine.derate_floor` | 0.4 | - | 估計：降功率下限，讓車仍能行駛 |
| `cooling.conductance_per_area_speed` | 81 | J/(m^3*K) | 估計：使範例車在平均 60 m/s 時引擎穩定在約 110 °C |
| `cooling.inlet_ref_area_m2` | 0.05 | m^2 | 估計：進氣口參考面積，取範例車的值 |
| `cooling.min_air_speed_mps` | 10 | m/s | 估計：低速時風扇提供的等效風速 |
| `cooling.radiator_mass_per_area_kgpm2` | 40 | kg/m^2 | 估計：含冷卻液與管路的散熱器面密度 |
| `cooling.radiator_drag_coefficient` | 0.08 | - | 估計：散熱器面積增加的阻力面積比例（D3） |
| `cooling.inlet_drag_coefficient` | 1 | - | 估計：進氣口面積幾乎全部計入阻力面積（D3） |

## 6. 可靠度與損壞

`R = clamp(1 − 機械磨耗 − 熱磨耗, 0, 1)`，磨耗在安全值到失效值之間由 0 線性升到 1。機械磨耗用 `max_rpm` 下的活塞平均速度。

| 鍵 | 值 | 單位 | 出處 |
| --- | --- | --- | --- |
| `reliability.piston_speed_safe_mps` | 27 | m/s | 估計：略高於 53 mm 行程 15000 rpm 的 26.5 m/s |
| `reliability.piston_speed_fail_mps` | 45 | m/s | 估計：遠超現行賽車引擎的活塞速度 |
| `reliability.engine_temp_safe_C` | 125 | degC | 估計：比降功率溫度低 5 K，讓磨耗早於降功率開始 |
| `reliability.engine_temp_fail_C` | 160 | degC | 估計：持續在此溫度視為失效 |
| `reliability.damage_below` | 0.8 | - | 遊戲設定：低於此值開始受損 |
| `reliability.retire_below` | 0.3 | - | 遊戲設定：低於此值退賽 |
| `reliability.min_power_factor` | 0.6 | - | 遊戲設定：最大損壞時剩餘功率 |
| `reliability.min_grip_factor` | 0.85 | - | 遊戲設定：最大損壞時剩餘抓地力 |

## 7. 空力

翼：`ClA = A·(c0 + c1·角度)·(1 + g·(片數−1))`，`CdA = A·cd0 + ki·ClA²/A`。底板：`ClA = (base + per_deg·擴散器角度)·H(h)`，`CdA = ClA/LD`。車身：`CdA = cd_body·迎風面積`。離地高度 `h = 靜態值 − 軸下壓力/(2·彈簧剛度)`，`H = 1 + gain·(h_ref − h)`，低於失速高度後改為下降。

| 鍵 | 值 | 單位 | 出處 |
| --- | --- | --- | --- |
| `aero.wing_cl_zero` | 0.6 | - | 估計：零角度時帶彎度翼片的升力係數 |
| `aero.wing_cl_per_deg` | 0.045 | 1/deg | 估計：小於薄翼理論的每度約 0.11，反映低展弦比與接地效應折減 |
| `aero.wing_element_gain` | 0.25 | - | 估計：每多一片翼增加 25% 升力 |
| `aero.wing_cd_zero` | 0.02 | - | 估計：假設翼型零升阻力很小，主要阻力來自誘導阻力 |
| `aero.wing_induced_factor` | 0.1 | - | 估計：誘導阻力係數，約對應低展弦比翼 |
| `aero.floor_cla_base_m2` | 1.8 | m^2 | 估計：使範例車總 ClA 約 4.2，底板占一半以上 |
| `aero.floor_cla_per_deg_m2` | 0.05 | m^2/deg | 估計：擴散器每度增加的下壓力面積 |
| `aero.floor_lift_to_drag` | 14 | - | 估計：底板下壓力效率高於翼片 |
| `aero.floor_front_fraction` | 0.45 | - | 估計：底板下壓力落在前軸的比例 |
| `aero.body_cd` | 0.38 | - | 估計：含外露車輪，使範例車總 CdA 約 1.1 |
| `aero.ride_ref_height_m` | 0.05 | m | 估計：底板效率的參考平均離地高度 |
| `aero.ride_gain_pm` | 4 | 1/m | 估計：每降低 1 cm 下壓力增加 4% |
| `aero.ride_stall_height_m` | 0.01 | m | 估計：假設離地 1 cm 以下底板氣流堵塞而失速 |
| `aero.ride_stall_loss_pm` | 20 | 1/m | 估計：失速後每降低 1 cm 損失 20% |

## 8. 輪胎

峰值力 `D = μ_ref·(寬/寬_ref)^w·Fz·(Fz/Fz_ref)^(−n)·exp(−((T−T_opt)/width)²)`。側向力用 Magic Formula，用於滑移角與不足轉向梯度。輪胎熱以每軸一個溫度計算。

| 鍵 | 值 | 單位 | 出處 |
| --- | --- | --- | --- |
| `tire.mu_ref_soft` | 1.65 | - | 估計：熱熔賽車胎峰值摩擦係數量級，軟胎最高 |
| `tire.mu_ref_medium` | 1.55 | - | 估計：中性胎，使範例車在半徑 150 m 約 5 g |
| `tire.mu_ref_hard` | 1.45 | - | 估計：比中性胎低 0.10，硬胎抓地最低 |
| `tire.temp_opt_soft_C` | 90 | degC | 估計：軟配方工作溫度較低，比中性胎低 10 K |
| `tire.temp_opt_medium_C` | 100 | degC | 估計：假設中性胎的工作溫度約 100 °C |
| `tire.temp_opt_hard_C` | 110 | degC | 估計：硬配方工作溫度較高，比中性胎高 10 K |
| `tire.temp_width_C` | 80 | degC | 估計：偏離工作溫度 40 K 時抓地約降 22% |
| `tire.temp_warning_band_C` | 35 | degC | 遊戲設定：偏離超過此值時發出過冷或過熱警告 |
| `tire.load_sensitivity` | 0.1 | - | 估計：負荷加倍時摩擦係數約降 7% |
| `tire.fz_ref_N` | 4000 | N | 估計：約為範例車中速時單輪平均負荷 |
| `tire.width_ref_m` | 0.355 | m | 估計：參考胎寬，取範例車的值 |
| `tire.width_exponent` | 0.15 | - | 估計：胎寬對抓地力的弱相依 |
| `tire.mf_lat_b` | 10 | - | 估計：Magic Formula 側向剛度因子 |
| `tire.mf_lat_c` | 1.4 | - | 估計：取 1.4，使側向力峰值後只緩慢下降 |
| `tire.mf_lat_e` | -0.5 | - | 估計：取小幅負值，讓側向力峰值附近較平緩 |
| `tire.rolling_resistance` | 0.012 | - | 估計：假設賽車胎滾動阻力約百分之一，未查證量測值 |
| `tire.heat_fraction` | 0.025 | - | 估計：輪胎力乘車速中轉為胎體熱的比例；另計滾動阻力生熱後由 0.04 下修（docs/decisions/0007 第 5 節） |
| `tire.thermal_capacity_JpK` | 30000 | J/K | 估計：每軸兩條胎，約 20 kg 橡膠 |
| `tire.conductance_base_WpK` | 50 | W/K | 估計：假設靜止時每軸兩胎的對流與輪圈散熱 |
| `tire.conductance_per_speed` | 3.5 | J/(m*K) | 估計：每軸隨車速增加的散熱，使胎溫落在約 100 °C |
| `tire.start_temp_C` | 90 | degC | 估計：暖胎後的起始溫度，直線測試使用 |

## 9. 煞車

碟質量 `m = 密度·厚度·環形比例·π·D²/4`。煞車力上限 `D·k`，仍受輪胎抓地限制。

| 鍵 | 值 | 單位 | 出處 |
| --- | --- | --- | --- |
| `brake.force_per_diameter_Npm` | 200000 | N/m | 估計：使 0.3 m 碟總煞車力上限約 60 kN |
| `brake.disc_thickness_m` | 0.032 | m | 估計：假設通風碟厚 32 mm，未查證量測值 |
| `brake.disc_annulus_fraction` | 0.6 | - | 估計：扣除中央與通風孔的實體比例 |
| `brake.caliper_mass_kg` | 2.5 | kg | 估計：假設每輪賽車卡鉗含來令片 2.5 kg |
| `brake.carbon_density_kgpm3` | 1750 | kg/m^3 | 估計：碳碳複合材料密度量級 |
| `brake.steel_density_kgpm3` | 7850 | kg/m^3 | 估計：取鋼材常用的概略密度，未另查證 |
| `brake.carbon_specific_heat_JpkgK` | 1400 | J/(kg*K) | 估計：碳碳材料高溫比熱量級 |
| `brake.steel_specific_heat_JpkgK` | 500 | J/(kg*K) | 估計：取鋼材常用的概略比熱，未另查證 |
| `brake.carbon_fade_temp_C` | 1000 | degC | 估計：假設碳碳煞車到約 1000 °C 才開始衰退 |
| `brake.steel_fade_temp_C` | 650 | degC | 估計：假設鋼碟比碳碳早衰退，取 650 °C |
| `brake.fade_slope_pK` | 0.002 | 1/K | 估計：每超過 100 K 煞車力減 20% |
| `brake.fade_floor` | 0.5 | - | 估計：衰退下限取一半，避免完全失去煞車 |
| `brake.conductance_base_WpK` | 10 | W/K | 估計：假設靜止時每碟的輻射與自然對流散熱 |
| `brake.conductance_per_speed` | 2 | J/(m*K) | 估計：每碟隨車速增加的散熱 |
| `brake.start_temp_C` | 400 | degC | 估計：行駛中的起始碟溫，直線測試使用 |

## 10. 質量

| 鍵 | 值 | 單位 | 出處 |
| --- | --- | --- | --- |
| `mass.driver_kg` | 82 | kg | 公開資料：2025 年車手最低重量 82 kg（頁面無法開啟，僅依搜尋摘要） https://sportskeeda.com/f1/news-explained-why-minimum-f1-driver-weight-raised-82kg |
| `mass.engine_base_kg` | 40 | kg | 估計：使範例車引擎、渦輪、馬達、電池合計 150 kg https://mercedesamgf1.com/f1-w15-2024-technical-specifications |
| `mass.engine_per_cylinder_kg` | 7 | kg | 估計：與引擎基本質量一起推算，缸數相關部分 |
| `mass.engine_per_displacement_kgpm3` | 12000 | kg/m^3 | 估計：同上，排氣量相關部分，1.6 L 約 19 kg |
| `mass.turbo_kg` | 12 | kg | 估計：假設渦輪增壓器加中冷器附加 12 kg |
| `mass.monocoque_carbon_composite_kg` | 110 | kg | 估計：碳纖單體殼含防撞結構 |
| `mass.monocoque_aluminium_kg` | 165 | kg | 估計：鋁合金約比碳纖重 50% |
| `mass.monocoque_titanium_kg` | 150 | kg | 估計：假設鈦合金單體殼質量介於碳纖與鋁之間 |
| `mass.gearbox_kg` | 40 | kg | 估計：假設變速箱加差速器合計 40 kg |
| `mass.bodywork_floor_kg` | 60 | kg | 估計：假設覆蓋件、底板與擴散器合計 60 kg |
| `mass.suspension_kg` | 50 | kg | 估計：假設四輪懸臂、避震器與轉向合計 50 kg |
| `mass.systems_kg` | 160 | kg | 估計：電子、液壓、安全結構等；由 F1 最低車重 798 kg 扣除其他項目回推 https://en.wikipedia.org/wiki/Formula_One_car |
| `mass.wing_per_area_element_kgpm2` | 10 | kg/m^2 | 估計：每片每平方公尺翼面質量 |
| `mass.wheel_kg` | 8 | kg | 估計：假設每輪輪圈加固定件 8 kg，未含輪胎 |
| `mass.tyre_per_width_kgpm` | 35 | kg/m | 估計：每條胎質量與胎寬成比例，0.355 m 約 12 kg |

## 11. 零件位置

車輪與煞車位於兩軸、高度等於輪胎滾動半徑，屬幾何關係，不需校準。

| 鍵 | 值 | 單位 | 出處 |
| --- | --- | --- | --- |
| `position.driver_x_frac` | 0.35 | - | 估計：座艙在車身前段；0 為前軸、1 為後軸 |
| `position.driver_height_m` | 0.25 | m | 估計：座艙在車身前段的重心高度 |
| `position.monocoque_x_frac` | 0.35 | - | 估計：單體殼包覆座艙；0 為前軸、1 為後軸 |
| `position.monocoque_height_m` | 0.25 | m | 估計：單體殼包覆座艙的重心高度 |
| `position.engine_x_frac` | 0.72 | - | 估計：中置引擎；0 為前軸、1 為後軸 |
| `position.engine_height_m` | 0.28 | m | 估計：假設曲軸貼近底板，引擎重心高 0.28 m |
| `position.ers_motor_x_frac` | 0.65 | - | 估計：馬達接在曲軸前端；0 為前軸、1 為後軸 |
| `position.ers_motor_height_m` | 0.2 | m | 估計：馬達接在曲軸前端的重心高度 |
| `position.ers_battery_x_frac` | 0.55 | - | 估計：電池在油箱下方；0 為前軸、1 為後軸 |
| `position.ers_battery_height_m` | 0.15 | m | 估計：電池在油箱下方的重心高度 |
| `position.gearbox_x_frac` | 1 | - | 估計：後軸位置；0 為前軸、1 為後軸 |
| `position.gearbox_height_m` | 0.28 | m | 估計：與引擎同軸安裝，重心高度取相同值 |
| `position.radiator_x_frac` | 0.55 | - | 估計：側箱內；0 為前軸、1 為後軸 |
| `position.radiator_height_m` | 0.3 | m | 估計：側箱內傾斜安裝，重心略高於引擎 |
| `position.front_wing_x_frac` | -0.3 | - | 估計：超出前軸；0 為前軸、1 為後軸 |
| `position.front_wing_height_m` | 0.15 | m | 估計：前翼貼近地面，含鼻錐支架取 0.15 m |
| `position.rear_wing_x_frac` | 1.2 | - | 估計：超出後軸且位置高；0 為前軸、1 為後軸 |
| `position.rear_wing_height_m` | 0.75 | m | 估計：超出後軸且位置高的重心高度 |
| `position.bodywork_x_frac` | 0.55 | - | 估計：底板與覆蓋件；0 為前軸、1 為後軸 |
| `position.bodywork_height_m` | 0.2 | m | 估計：底板與覆蓋件的重心高度 |
| `position.systems_x_frac` | 0.5 | - | 估計：分散配置；0 為前軸、1 為後軸 |
| `position.systems_height_m` | 0.25 | m | 估計：電子與液壓分散在車身中低處的平均高度 |
| `position.fuel_x_frac` | 0.55 | - | 估計：座艙後方油箱；0 為前軸、1 為後軸 |
| `position.fuel_height_m` | 0.2 | m | 估計：座艙後方油箱的重心高度 |
| `position.suspension_x_frac` | 0.5 | - | 估計：假設前後懸吊質量相近，取軸距中點 |
| `position.suspension_pushrod_height_m` | 0.32 | m | 估計：推桿式的搖臂位置較高 |
| `position.suspension_pullrod_height_m` | 0.26 | m | 估計：拉桿式的搖臂位置較低 |

## 12. 傳動

| 鍵 | 值 | 單位 | 出處 |
| --- | --- | --- | --- |
| `drivetrain.efficiency` | 0.95 | - | 估計：變速箱與差速器的傳遞效率 |

## 13. 粗算檢查

在專案外用上列數值對範例車做簡化計算（不是模擬器，沒有胎溫、熱模型與彎道的阻力限制），確認清單彼此一致：

| 項目 | 粗算 | `docs/physics.md` 範圍 |
| --- | --- | --- |
| 總重（最後一圈油量） | 796 kg | 750 到 900 |
| 峰值功率（含 ERS） | 766 kW | 600 到 850 |
| 最高速 | 359 km/h（99.7 m/s） | 340 到 413 km/h |
| 半徑 150 m 側向加速度 | 5.1 g | 3.5 到 6.5 |
| 完賽油量 | 100 kg | 70 到 150 |
| 前軸重量比例、質心高度 | 0.47、0.27 m | 未列範圍 |
| ClA、CdA、前軸下壓力比例（50 m/s） | 4.24、1.09、0.46 | 未列範圍 |

估計值是看著這些結果調整的，因此範例車落在範圍內只代表清單自洽，不能當作模型已被驗證。實際模擬加入胎溫等效應後結果會偏移；若需要再調整數值，會先告知使用者。
