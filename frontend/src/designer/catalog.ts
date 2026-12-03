/** The six module panels built from the parts catalog, and changes to a car. */
import type { CarSpec, Part } from "../api/types";
import { groupByField } from "./budget";
import { FIELD_LABELS } from "./labels";
import { readValue, writeValue } from "./path";

export { readValue };

export type Field =
  | { path: string; kind: "range"; min: number; max: number; cost: number }
  | { path: string; kind: "options"; options: { value: string; cost: number }[] }
  | { path: string; kind: "free"; cost: number };

export interface Module {
  id: string;
  title: string;
  fields: Field[];
}

// Contract section 3.1: the six design modules and their CarSpec blocks.
const MODULES: [string, string, string[]][] = [
  ["power_unit", "動力單元", ["power_unit"]],
  ["aero", "空力套件", ["aero"]],
  ["chassis", "底盤與懸吊", ["chassis"]],
  ["tires_brakes", "輪胎與煞車", ["tires", "brakes"]],
  ["cooling_weight", "冷卻與重量", ["cooling", "weight"]],
  ["livery", "外觀塗裝", ["livery"]],
];

function toField(path: string, rows: Part[]): Field {
  const row = rows[0];
  if (row.key.includes("=")) {
    const options = rows.map((r) => ({ value: r.key.slice(path.length + 1), cost: r.cost }));
    if (options.every((o) => Number.isFinite(Number(o.value)))) {
      options.sort((a, b) => Number(a.value) - Number(b.value));
    }
    return { path, kind: "options", options };
  }
  if (row.min_value === null || row.max_value === null) {
    return { path, kind: "free", cost: row.cost };
  }
  return { path, kind: "range", min: row.min_value, max: row.max_value, cost: row.cost };
}

export function buildModules(parts: Part[]): Module[] {
  const known = Object.keys(FIELD_LABELS);
  const order = (path: string) => {
    const index = known.indexOf(path);
    return index < 0 ? known.length : index;
  };
  const fields = [...groupByField(parts)]
    .map(([path, rows]) => toField(path, rows))
    .sort((a, b) => order(a.path) - order(b.path));
  return MODULES.map(([id, title, blocks]) => ({
    id,
    title,
    fields: fields.filter((f) => blocks.includes(f.path.split(".")[0])),
  }));
}

/** The car after one control changed to raw. The type of the field is kept, and
 * rules C1 and C3 are followed so that one change cannot break them.
 */
export function changeValue(car: CarSpec, path: string, raw: string, defaults: CarSpec): CarSpec {
  const old = readValue(car, path);
  let value: string | number = raw;
  if (typeof old === "number") {
    value = Number(raw);
    // An emptied number box is not a zero.
    if (raw.trim() === "" || !Number.isFinite(value)) return car;
  }
  let changed = writeValue(car, path, value);
  const power = changed.power_unit;
  if (path === "power_unit.aspiration") {
    if (value === "na") power.boost_ratio = 1;
    else if (power.boost_ratio === 1) power.boost_ratio = defaults.power_unit.boost_ratio;
  }
  if (path === "power_unit.ers_capacity_J") {
    if (value === 0) power.ers_power_W = 0;
    else if (old === 0) power.ers_power_W = defaults.power_unit.ers_power_W;
  }
  return changed;
}
