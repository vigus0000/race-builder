// Generated from the backend OpenAPI document by `make gen-types`.
// Do not edit.

export interface Aero {
  front_wing: Wing;
  rear_wing: Wing;
  diffuser_angle_deg: number;
  ride_height_front_m: number;
  ride_height_rear_m: number;
  frontal_area_m2: number;
}

export interface Brakes {
  disc_diameter_m: number;
  material: "steel" | "carbon_carbon";
  bias_front: number;
}

export interface Car {
  id: number;
  name: string;
}

export interface CarCreate {
  name: string;
}

export interface CarSpec {
  schema_version: 1;
  power_unit: PowerUnit;
  aero: Aero;
  chassis: Chassis;
  tires: Tires;
  brakes: Brakes;
  cooling: Cooling;
  weight: Weight;
  livery: Livery;
  unlocks: string[];
}

export interface CarSummary {
  total_mass_kg: number;
  fuel_mass_kg: number;
  cg_height_m: number;
  weight_front_frac: number;
  peak_power_W: number;
  peak_torque_Nm: number;
  downforce_ref_N: number;
  drag_ref_N: number;
  aero_balance_front_frac: number;
}

export interface CarVersion {
  id: number;
  car_id: number;
  version: number;
  spec_hash: string;
  spec: CarSpec;
}

export interface CarVersionRef {
  car_version_id: number;
}

export interface Chassis {
  wheelbase_m: number;
  track_front_m: number;
  track_rear_m: number;
  monocoque_material: "aluminium" | "carbon_composite" | "titanium";
  suspension_type: "pushrod" | "pullrod";
  spring_rate_front_Npm: number;
  spring_rate_rear_Npm: number;
  damper_rate_front_Nspm: number;
  damper_rate_rear_Nspm: number;
  arb_front_Nm_per_rad: number;
  arb_rear_Nm_per_rad: number;
}

export interface Cooling {
  radiator_area_m2: number;
  inlet_area_m2: number;
}

export interface CornerParams {
  radius_m?: number;
}

export interface CornerResult {
  schema_version: 1;
  fidelity: "full" | "fast";
  model_version: string;
  spec_hash: string;
  summary: CarSummary;
  warnings: Warning[];
  test_type: "corner";
  track_slug: null;
  radius_m: number;
  v_max_mps: number;
  ay_max_g: number;
  balance: "understeer" | "neutral" | "oversteer";
  understeer_gradient_deg_per_g: number;
  samples: TimeSeries;
}

export interface DesignSetup {
  budget_limit: number;
  default_car: CarSpec;
}

export interface ErrorBody {
  error: ErrorInfo;
}

export interface ErrorDetail {
  path: string;
  reason: string;
}

export interface ErrorInfo {
  code: "validation_error" | "not_found" | "forbidden" | "conflict" | "bad_request" | "internal_error";
  message: string;
  details: ErrorDetail[];
}

export interface EstimateRequest {
  car: CarSpec;
  base?: CarSpec | CarVersionRef | null;
  track_slug: string;
}

export interface EstimateResult {
  fidelity: "fast";
  model_version: string;
  current: Metrics;
  base: Metrics;
  delta: Metrics;
  uncertainty_pct: number;
  main_cost: "lap_time_s" | "v_max_mps" | "ay_max_g" | "brake_dist_300_0_m" | "tire_temp_max_C" | "engine_temp_max_C" | "reliability_index" | "downforce_ref_N" | "drag_ref_N" | "total_mass_kg" | "peak_power_W" | null;
}

export interface LapResult {
  schema_version: 1;
  fidelity: "full" | "fast";
  model_version: string;
  spec_hash: string;
  summary: CarSummary;
  warnings: Warning[];
  test_type: "lap";
  track_slug: string;
  lap_time_s: number;
  sector_times_s: number[];
  v_max_mps: number;
  v_min_mps: number;
  ay_max_g: number;
  ax_brake_max_g: number;
  tire_temp_max_C: number;
  engine_temp_max_C: number;
  reliability_index: number;
  retirement_risk: number;
  reliability_parts: ReliabilityParts;
  tyre_life_front_m: number | null;
  tyre_life_rear_m: number | null;
  pit_stops: number;
  samples: TimeSeries;
}

export interface Livery {
  primary_color: string;
  secondary_color: string;
  pattern: "solid" | "stripe" | "checker" | "gradient";
  number: number;
}

export interface Metrics {
  lap_time_s: number;
  v_max_mps: number;
  ay_max_g: number;
  brake_dist_300_0_m: number;
  tire_temp_max_C: number;
  engine_temp_max_C: number;
  reliability_index: number;
  downforce_ref_N: number;
  drag_ref_N: number;
  total_mass_kg: number;
  peak_power_W: number;
}

export interface Part {
  key: string;
  min_value: number | null;
  max_value: number | null;
  cost: number;
}

export interface Player {
  id: number;
  name: string;
}

export interface PlayerCreate {
  name: string;
}

export interface PowerUnit {
  cylinders: number;
  displacement_m3: number;
  aspiration: "na" | "turbo";
  boost_ratio: number;
  max_rpm: number;
  gear_ratios: number[];
  ers_capacity_J: number;
  ers_power_W: number;
}

export interface ReliabilityParts {
  engine_thermal: number;
  engine_mechanical: number;
  tyre_front: number;
  tyre_rear: number;
}

export interface RunRecord {
  run_id: number;
  result: LapResult | StraightResult | CornerResult | WindResult;
}

export interface Sector {
  name: string;
  start_s_m: number;
}

export interface SimRequest {
  car: CarSpec | CarVersionRef;
  test_type: "wind" | "straight" | "corner" | "lap";
  fidelity: "full" | "fast";
  track_slug?: string | null;
  fuel_mode?: "race" | "final_lap";
  params?: WindParams | StraightParams | CornerParams | null;
}

export interface SimResponse {
  run_id: number;
  cached: boolean;
  elapsed_ms: number;
  result: LapResult | StraightResult | CornerResult | WindResult;
}

export type SimResult = LapResult | StraightResult | CornerResult | WindResult;

export interface StraightParams {
  mode?: "accel" | "brake";
  v_start_mps?: number | null;
  v_end_mps?: number | null;
}

export interface StraightResult {
  schema_version: 1;
  fidelity: "full" | "fast";
  model_version: string;
  spec_hash: string;
  summary: CarSummary;
  warnings: Warning[];
  test_type: "straight";
  track_slug: null;
  mode: "accel" | "brake";
  duration_s: number;
  distance_m: number;
  v_end_mps: number;
  samples: TimeSeries;
}

export interface TimeSeries {
  s_m: number[];
  t_s: number[];
  x_m: number[];
  y_m: number[];
  v_mps: number[];
  gear: number[];
  rpm: number[];
  throttle: number[];
  brake: number[];
  ax_g: number[];
  ay_g: number[];
  fz_front_N: number[];
  fz_rear_N: number[];
  tire_temp_front_C: number[];
  tire_temp_rear_C: number[];
  engine_temp_C: number[];
  brake_temp_C: number[];
  ers_soc: number[];
  drive_state: number[];
}

export interface Tires {
  compound: "soft" | "medium" | "hard";
  width_m: number;
  rolling_radius_m: number;
}

export interface Track {
  schema_version: 1;
  slug: string;
  name: string;
  source: string;
  downforce_class: "low" | "mid" | "high";
  closed: boolean;
  ds_m: number;
  x_m: number[];
  y_m: number[];
  curvature_1pm: number[];
  grade: number[];
  bank_rad: number[];
  friction_scale: number[];
  sectors: Sector[];
}

export interface TrackSummary {
  slug: string;
  name: string;
  source: string;
  downforce_class: "low" | "mid" | "high";
  closed: boolean;
  length_m: number;
}

export interface Warning {
  code: "engine_overtemp" | "tire_overtemp" | "tire_cold" | "brake_fade" | "power_derate" | "ers_depleted" | "traction_limited" | "reliability_low" | "vehicle_damage" | "retired" | "tyre_wear" | "not_converged";
  at_s_m: number | null;
  severity: "info" | "warn" | "critical";
}

export interface Weight {
  ballast_mass_kg: number;
  ballast_x_frac: number;
  ballast_height_m: number;
}

export interface WindParams {
  speeds_mps?: number[];
}

export interface WindResult {
  schema_version: 1;
  fidelity: "full" | "fast";
  model_version: string;
  spec_hash: string;
  summary: CarSummary;
  warnings: Warning[];
  test_type: "wind";
  track_slug: null;
  speed_mps: number[];
  downforce_N: number[];
  drag_N: number[];
  balance_front_frac: number[];
  lift_drag_ratio: number[];
}

export interface Wing {
  elements: number;
  angle_deg: number;
  area_m2: number;
}
