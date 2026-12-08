/** Cost of a car (docs/contract.md section 9.3). The backend computes the same. */
import type { Part } from "../api/types";
import { fieldPath, readValue } from "./path";

/** Absorbs binary rounding when the cost equals the limit. */
const TOLERANCE = 1e-6;

export interface Quote {
  total: number;
  remaining: number;
  over: boolean;
  /** Paths whose value the catalog does not sell, sorted. */
  invalid: string[];
}

export function groupByField(parts: Part[]): Map<string, Part[]> {
  const fields = new Map<string, Part[]>();
  for (const part of parts) {
    const path = fieldPath(part.key);
    const rows = fields.get(path);
    if (rows) rows.push(part);
    else fields.set(path, [part]);
  }
  return fields;
}

/** The cost of one field, or null when the catalog does not sell the value. */
function costOf(path: string, rows: Part[], value: unknown): number | null {
  const row = rows[0];
  if (row.key.includes("=")) {
    const chosen = `${path}=${value}`;
    return rows.find((r) => r.key === chosen)?.cost ?? null;
  }
  if (row.min_value === null || row.max_value === null) return row.cost;
  const number = value as number;
  if (!(row.min_value <= number && number <= row.max_value)) return null;
  const span = row.max_value - row.min_value;
  return span ? (row.cost * (number - row.min_value)) / span : 0;
}

/** What one setting of the car costs now; 0 when it is not sold. */
export function fieldCost(parts: Part[], car: object, path: string): number {
  const rows = groupByField(parts).get(path);
  return rows ? (costOf(path, rows, readValue(car, path)) ?? 0) : 0;
}

export function quote(parts: Part[], car: object, limit: number): Quote {
  const fields = groupByField(parts);
  let total = 0;
  const invalid: string[] = [];
  for (const path of [...fields.keys()].sort()) {
    const cost = costOf(path, fields.get(path)!, readValue(car, path));
    if (cost === null) invalid.push(path);
    else total += cost;
  }
  return { total, remaining: limit - total, over: total - limit > TOLERANCE, invalid };
}
