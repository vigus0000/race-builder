/** Shared data for the designer tests. Modules are loaded inside each test so
 * that every test reports its own result. The shared fixtures lie outside the
 * frontend folder, so they are imported statically.
 */
import budgetCases from "../../shared/fixtures/budget.json";
import example from "../../shared/fixtures/cars/example.json";

export const BUDGET_CASES: any[] = budgetCases.cases;

export async function load(path: string): Promise<any> {
  return import(/* @vite-ignore */ path);
}

export async function exampleCar(): Promise<any> {
  return structuredClone(example);
}

function option(key: string, cost: number) {
  return { key, min_value: null, max_value: null, cost };
}

function range(key: string, min_value: number, max_value: number, cost: number) {
  return { key, min_value, max_value, cost };
}

/** A small catalog, sorted by key like GET /api/parts. Test data, not the game's. */
export const MINI_PARTS = [
  range("aero.front_wing.angle_deg", 0, 45, 0),
  option("brakes.material=carbon_carbon", 80),
  option("brakes.material=steel", 20),
  range("chassis.wheelbase_m", 2, 4.5, 0),
  range("cooling.radiator_area_m2", 0.05, 1.5, 80),
  range("livery.number", 0, 99, 0),
  option("livery.pattern=solid", 0),
  option("livery.pattern=stripe", 0),
  option("livery.primary_color", 0),
  option("power_unit.aspiration=na", 0),
  option("power_unit.aspiration=turbo", 80),
  range("power_unit.boost_ratio", 1, 4, 150),
  option("power_unit.cylinders=10", 180),
  option("power_unit.cylinders=6", 100),
  option("power_unit.cylinders=8", 140),
  range("power_unit.ers_capacity_J", 0, 50_000_000, 200),
  range("power_unit.ers_power_W", 0, 1_500_000, 200),
  option("tires.compound=medium", 40),
  option("tires.compound=soft", 70),
  range("weight.ballast_mass_kg", 0, 200, 0),
];

/** What the example car costs with MINI_PARTS. */
export const EXAMPLE_COST = 80 + 100 + 100 + 16 + 16 + 40 + 80 + (0.35 / 1.45) * 80;

export const METRICS = [
  "lap_time_s",
  "v_max_mps",
  "ay_max_g",
  "brake_dist_300_0_m",
  "tire_temp_max_C",
  "engine_temp_max_C",
  "reliability_index",
  "downforce_ref_N",
  "drag_ref_N",
  "total_mass_kg",
  "peak_power_W",
];

function metrics(values: Record<string, number> = {}): Record<string, number> {
  return Object.fromEntries(METRICS.map((name) => [name, values[name] ?? 0]));
}

export function estimate(
  delta: Record<string, number> = {},
  mainCost: string | null = null,
): any {
  return {
    fidelity: "fast",
    model_version: "sim-L2-0.0.0+cal.00000000",
    current: metrics(),
    base: metrics(),
    delta: metrics(delta),
    uncertainty_pct: 0.9,
    main_cost: mainCost,
  };
}

export const TRACKS = ["speedway", "composite", "twisty"].map((slug) => ({
  slug,
  name: slug,
  source: "original",
  downforce_class: "mid",
  closed: true,
  length_m: 3000,
}));
