/** What changing each setting does **in this simulation**, not in racing at large.
 *
 * Written from runs on 2026-12-08: the example car on the composite track,
 * one setting changed at a time (docs/decisions/0012 3). Another car or track
 * can behave differently. Check these again when the physics changes.
 */

export interface Help {
  what: string;
  /** How much the lap time can move across the setting's range. */
  effect: "大" | "中" | "小" | "無";
  up?: string;
  down?: string;
  /** For settings that are a choice rather than a size. */
  choices?: string;
  note?: string;
}

const NO_LAP = "只改變外觀，不影響模擬結果。";

export const HELP: Record<string, Help> = {
  "power_unit.cylinders": {
    what: "引擎的汽缸數。",
    effect: "中",
    up: "峰值功率較高、行程短，高轉速時比較耐用；但引擎更重、更熱、更耗油。",
    down: "引擎較輕、較涼、省油，功率較少。",
    note: "範例車上 10 缸比 6 缸慢約 0.5 s：多出的重量大於多出的功率。",
  },
  "power_unit.displacement_m3": {
    what: "引擎每個循環吸入的容積，是動力大小的基礎。",
    effect: "大",
    up: "功率和最高速增加；同時更重、更熱、更耗油，加太多可靠度會下降。",
    down: "車較輕、引擎較涼，但直線明顯變慢。",
    note: "引擎過熱時要加大散熱器或進氣口。",
  },
  "power_unit.aspiration": {
    what: "引擎吸進空氣的方式。",
    effect: "大",
    choices:
      "渦輪：可用增壓比提高功率。自然進氣：增壓比固定為 1，輕約 45 kg、輪胎較耐用，" +
      "但範例車少約 370 kW、單圈慢約 10 s。",
  },
  "power_unit.boost_ratio": {
    what: "渦輪把進氣壓到大氣壓的幾倍。",
    effect: "大",
    up: "功率和最高速明顯增加；引擎更熱、車略重、更耗油。",
    down: "直線變慢，引擎較涼。",
    note: "只有渦輪引擎能調整。",
  },
  "power_unit.max_rpm": {
    what: "引擎允許的最高轉速。",
    effect: "大",
    up: "功率增加；引擎更熱，活塞速度變高，太高會降低可靠度。",
    down: "功率和最高速下降，引擎較涼。",
    note: "超過某個轉速後，圈速進步很少。",
  },
  "power_unit.ers_capacity_J": {
    what: "能量回收系統的電池能存多少電。",
    effect: "大",
    up: "電力輔助能用更久，但電池很重。範例車上加大容量反而變慢。",
    down: "車變輕，電力較早用完。",
    note: "設為 0 就沒有電力輔助。",
  },
  "power_unit.ers_power_W": {
    what: "電動馬達最多能額外輸出的功率。",
    effect: "小",
    up: "直線加速和最高速增加；馬達較重，煞車距離略長。",
    down: "車較輕，直線略慢。",
  },
  "aero.front_wing.elements": {
    what: "前翼由幾片翼面組成。",
    effect: "中",
    up: "車頭下壓力增加：過彎較快、不易推頭；最高速略降。",
    down: "最高速略升；過彎變慢、煞車距離變長、容易推頭。",
    note: "「推頭」是前輪先滑、車轉不進彎；反過來後輪先滑是「甩尾」。",
  },
  "aero.front_wing.angle_deg": {
    what: "前翼與氣流的夾角。",
    effect: "中",
    up: "車頭下壓力和阻力增加：較不推頭，但最高速下降；角度太大圈速反而變慢。",
    down: "最高速較高；車頭抓地力不足，過彎變慢。",
  },
  "aero.front_wing.area_m2": {
    what: "前翼的大小。",
    effect: "中",
    up: "車頭下壓力增加，較不推頭；最高速下降。",
    down: "最高速較高；過彎變慢、煞車距離變長。",
  },
  "aero.rear_wing.elements": {
    what: "後翼由幾片翼面組成。",
    effect: "中",
    up: "車尾下壓力和阻力增加：車尾穩定，最高速下降。",
    down: "最高速較高；車尾較活。",
    note: "範例車上增加片數會變慢。",
  },
  "aero.rear_wing.angle_deg": {
    what: "後翼與氣流的夾角。",
    effect: "中",
    up: "車尾更穩、容易推頭；阻力大，最高速下降。",
    down: "最高速較高；後方下壓力少，過彎和煞車變差。",
  },
  "aero.rear_wing.area_m2": {
    what: "後翼的大小。",
    effect: "中",
    up: "車尾下壓力增加、容易推頭；最高速下降。",
    down: "最高速較高；過彎變慢、煞車距離變長。",
    note: "前後翼要平衡：只加一邊，另一邊會先滑。",
  },
  "aero.diffuser_angle_deg": {
    what: "車底後端上翹的角度，讓車底產生下壓力。",
    effect: "大",
    up: "下壓力增加很多、阻力增加不多：過彎快、煞車短。",
    down: "最高速略高，但過彎明顯變慢。",
    note: "是範例車上提升下壓力最划算的項目之一。",
  },
  "aero.ride_height_front_m": {
    what: "車頭底部離地面多高。",
    effect: "中",
    up: "車底下壓力減少，圈速變慢。",
    down: "車底下壓力增加；低到約 10 mm 時車底失速，下壓力反而消失。",
    note: "高速時下壓力會把車壓低，彈簧越軟壓得越低。前後高度差最多 100 mm。",
  },
  "aero.ride_height_rear_m": {
    what: "車尾底部離地面多高。",
    effect: "小",
    up: "車底下壓力減少。",
    down: "車底下壓力增加，圈速略快。",
    note: "前後高度差最多 100 mm。",
  },
  "aero.frontal_area_m2": {
    what: "從車頭正面看到的面積。",
    effect: "大",
    up: "空氣阻力增加，直線和圈速變慢。",
    down: "阻力減少，直線和圈速變快。",
    note: "目前遊戲裡縮小它沒有任何代價。",
  },
  "chassis.wheelbase_m": {
    what: "前輪軸到後輪軸的距離。",
    effect: "小",
    up: "圈速略慢，煞車距離略長。",
    down: "圈速略快，但太短時煞車距離也會變長。",
  },
  "chassis.track_front_m": {
    what: "左右前輪之間的距離。",
    effect: "小",
    up: "過彎抓地力略增。",
    down: "過彎抓地力略減。",
    note: "影響很小。",
  },
  "chassis.track_rear_m": {
    what: "左右後輪之間的距離。",
    effect: "小",
    up: "過彎抓地力略增。",
    down: "過彎抓地力略減。",
    note: "影響很小。",
  },
  "chassis.monocoque_material": {
    what: "車手座艙與車身主結構的材料。",
    effect: "中",
    choices: "碳纖最輕、最快。鈦合金重約 40 kg（慢約 0.7 s），鋁合金重約 55 kg（慢約 0.9 s）。",
  },
  "chassis.suspension_type": {
    what: "懸吊連桿的配置方式。",
    effect: "小",
    choices: "拉桿把懸吊重量放得比推桿低，重心略低。試算中圈速看不出差別。",
  },
  "chassis.spring_rate_front_Npm": {
    what: "前輪彈簧有多硬。",
    effect: "中",
    up: "高速時車頭下沉較少，車底下壓力變少；略容易推頭，圈速變慢。",
    down: "高速時車頭壓得較低、下壓力較多，圈速略快。",
  },
  "chassis.spring_rate_rear_Npm": {
    what: "後輪彈簧有多硬。",
    effect: "小",
    up: "較不推頭，圈速略快。",
    down: "高速時車尾下沉較多，最高速略升，圈速略慢。",
  },
  "chassis.damper_rate_front_Nspm": {
    what: "前避震阻尼。目前的物理模型沒有計算它，調整它不影響任何結果。",
    effect: "無",
  },
  "chassis.damper_rate_rear_Nspm": {
    what: "後避震阻尼。目前的物理模型沒有計算它，調整它不影響任何結果。",
    effect: "無",
  },
  "chassis.arb_front_Nm_per_rad": {
    what: "前防傾桿：限制過彎時車頭左右傾斜。",
    effect: "小",
    up: "更容易推頭，圈速略慢。",
    down: "較不推頭。",
  },
  "chassis.arb_rear_Nm_per_rad": {
    what: "後防傾桿：限制過彎時車尾左右傾斜。",
    effect: "小",
    up: "車尾較靈活、較不推頭，圈速略快。",
    down: "車尾較穩、較容易推頭。",
  },
  "tires.compound": {
    what: "輪胎橡膠的軟硬。",
    effect: "大",
    choices:
      "軟胎抓地力最好（比中性胎快約 2 s、煞車短），但磨得快、可能多停一次。" +
      "硬胎最耐磨，但慢約 4 s、煞車距離長約 15 m。",
    note: "圈速不含換胎花的時間。胎壽看回放下方的整圈表。",
  },
  "tires.width_m": {
    what: "輪胎的寬度，四輪相同。",
    effect: "大",
    up: "抓地力增加、圈速變快；車略重。",
    down: "車較輕，但抓地力明顯不足。",
  },
  "tires.rolling_radius_m": {
    what: "輪胎滾動時的半徑。",
    effect: "小",
    up: "最高速和圈速略降，引擎略涼。",
    down: "引擎略熱。",
  },
  "brakes.disc_diameter_m": {
    what: "煞車碟的大小。",
    effect: "小",
    up: "車略重，圈速略慢。",
    down: "車略輕，圈速略快。",
    note: "煞車距離主要受輪胎抓地力限制，碟再大也煞不短。",
  },
  "brakes.material": {
    what: "煞車碟的材質。",
    effect: "中",
    choices: "碳碳較輕、耐高溫（約 1000 °C 才衰退）。鋼重約 33 kg、約 650 °C 就開始衰退，但便宜。",
  },
  "brakes.bias_front": {
    what: "煞車力有多少分給前輪。",
    effect: "中",
    up: "前輪先鎖死，煞車距離變長。",
    down: "後輪先鎖死，煞車距離變長。",
    note: "有一個最佳值，往兩邊偏都會明顯變差。",
  },
  "cooling.radiator_area_m2": {
    what: "散熱器的大小。",
    effect: "大",
    up: "引擎溫度大幅降低；阻力略增，圈速略慢。",
    down: "阻力減少，但引擎過熱會降功率、可靠度下降。",
    note: "夠用就好：引擎溫度和可靠度正常時，不必再加大。",
  },
  "cooling.inlet_area_m2": {
    what: "讓冷卻空氣進入的開口大小。",
    effect: "大",
    up: "引擎較涼；阻力增加。",
    down: "阻力減少，但引擎過熱、可靠度下降。",
  },
  "weight.ballast_mass_kg": {
    what: "額外加在車上的重量。",
    effect: "大",
    up: "加速、過彎、煞車都變差。",
    down: "車越輕越快。",
    note: "只在想用它調整前後重量分配時才需要。",
  },
  "weight.ballast_x_frac": {
    what: "配重放在前後方向的哪裡：0% 在前軸，100% 在後軸。",
    effect: "中",
    up: "重量往後：較不推頭、車尾較活，煞車距離略長。",
    down: "重量往前：容易推頭，圈速變慢。",
    note: "配重質量是 0 時沒有作用。",
  },
  "weight.ballast_height_m": {
    what: "配重離地面多高。",
    effect: "小",
    up: "重心變高，圈速略慢、煞車距離略長。",
    down: "重心越低越好。",
    note: "配重質量是 0 時沒有作用。",
  },
  "livery.primary_color": { what: `車身主色。${NO_LAP}`, effect: "無" },
  "livery.secondary_color": { what: `圖案使用的副色。${NO_LAP}`, effect: "無" },
  "livery.pattern": { what: `車身塗裝圖案。${NO_LAP}`, effect: "無" },
  "livery.number": { what: `車身上的號碼（0 到 99）。${NO_LAP}`, effect: "無" },
};
