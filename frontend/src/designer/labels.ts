/** How fields are shown. Which controls exist, their ranges, options and costs
 * come only from the parts catalog; a field missing here still gets a control.
 */

export interface FieldLabel {
  label: string;
  unit?: string;
  /** Slider step; without one the range is cut into 200 steps. */
  step?: number;
}

// The order here is the order in the panels.
export const FIELD_LABELS: Record<string, FieldLabel> = {
  "power_unit.cylinders": { label: "缸數", unit: "個" },
  "power_unit.displacement_m3": { label: "排氣量", unit: "m³", step: 0.0001 },
  "power_unit.aspiration": { label: "進氣方式" },
  "power_unit.boost_ratio": { label: "增壓比", step: 0.05 },
  "power_unit.max_rpm": { label: "轉速上限", unit: "rpm", step: 100 },
  "power_unit.ers_capacity_J": { label: "ERS 容量", unit: "J", step: 100000 },
  "power_unit.ers_power_W": { label: "ERS 功率", unit: "W", step: 5000 },
  "aero.front_wing.elements": { label: "前翼片數", unit: "片" },
  "aero.front_wing.angle_deg": { label: "前翼攻角", unit: "deg", step: 0.5 },
  "aero.front_wing.area_m2": { label: "前翼面積", unit: "m²", step: 0.01 },
  "aero.rear_wing.elements": { label: "後翼片數", unit: "片" },
  "aero.rear_wing.angle_deg": { label: "後翼攻角", unit: "deg", step: 0.5 },
  "aero.rear_wing.area_m2": { label: "後翼面積", unit: "m²", step: 0.01 },
  "aero.diffuser_angle_deg": { label: "擴散器角度", unit: "deg", step: 0.5 },
  "aero.ride_height_front_m": { label: "前離地高度", unit: "m", step: 0.001 },
  "aero.ride_height_rear_m": { label: "後離地高度", unit: "m", step: 0.001 },
  "aero.frontal_area_m2": { label: "迎風面積", unit: "m²", step: 0.01 },
  "chassis.wheelbase_m": { label: "軸距", unit: "m", step: 0.01 },
  "chassis.track_front_m": { label: "前輪距", unit: "m", step: 0.01 },
  "chassis.track_rear_m": { label: "後輪距", unit: "m", step: 0.01 },
  "chassis.monocoque_material": { label: "單體殼材料" },
  "chassis.suspension_type": { label: "懸吊形式" },
  "chassis.spring_rate_front_Npm": { label: "前彈簧剛度", unit: "N/m", step: 1000 },
  "chassis.spring_rate_rear_Npm": { label: "後彈簧剛度", unit: "N/m", step: 1000 },
  "chassis.damper_rate_front_Nspm": { label: "前阻尼", unit: "N·s/m", step: 100 },
  "chassis.damper_rate_rear_Nspm": { label: "後阻尼", unit: "N·s/m", step: 100 },
  "chassis.arb_front_Nm_per_rad": { label: "前防傾桿剛度", unit: "N·m/rad", step: 1000 },
  "chassis.arb_rear_Nm_per_rad": { label: "後防傾桿剛度", unit: "N·m/rad", step: 1000 },
  "tires.compound": { label: "輪胎配方" },
  "tires.width_m": { label: "胎寬", unit: "m", step: 0.005 },
  "tires.rolling_radius_m": { label: "滾動半徑", unit: "m", step: 0.005 },
  "brakes.disc_diameter_m": { label: "煞車碟直徑", unit: "m", step: 0.005 },
  "brakes.material": { label: "煞車碟材質" },
  "brakes.bias_front": { label: "前煞車分配", step: 0.005 },
  "cooling.radiator_area_m2": { label: "散熱器面積", unit: "m²", step: 0.01 },
  "cooling.inlet_area_m2": { label: "進氣口面積", unit: "m²", step: 0.001 },
  "weight.ballast_mass_kg": { label: "配重質量", unit: "kg", step: 1 },
  "weight.ballast_x_frac": { label: "配重位置（0 前軸，1 後軸）", step: 0.01 },
  "weight.ballast_height_m": { label: "配重高度", unit: "m", step: 0.01 },
  "livery.primary_color": { label: "主色" },
  "livery.secondary_color": { label: "副色" },
  "livery.pattern": { label: "圖案" },
  "livery.number": { label: "車號", step: 1 },
};

export const OPTION_LABELS: Record<string, string> = {
  na: "自然進氣",
  turbo: "渦輪",
  aluminium: "鋁合金",
  carbon_composite: "碳纖複合",
  titanium: "鈦合金",
  pushrod: "推桿",
  pullrod: "拉桿",
  soft: "軟胎",
  medium: "中性胎",
  hard: "硬胎",
  steel: "鋼",
  carbon_carbon: "碳碳",
  solid: "單色",
  stripe: "條紋",
  checker: "方格",
  gradient: "漸層",
};

export function fieldLabel(path: string): FieldLabel {
  return FIELD_LABELS[path] ?? { label: path };
}
