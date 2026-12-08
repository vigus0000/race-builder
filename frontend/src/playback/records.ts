/** Saved laps, kept in the browser (docs/decisions/0012 5). A record holds the
 * design and the numbers of the lap; the samples come back by simulating the
 * design again.
 */
import type { CarSpec, LapResult } from "../api/types";
import type { KeyValueStorage } from "../designer/store";

const KEY = "racebuilder.runs";
export const MAX_RECORDS = 30;
/** One drives as the comparison, two more only on the map. */
export const MAX_GHOSTS = 3;

const NUMBERS = [
  "lap_time_s",
  "sector_times_s",
  "v_max_mps",
  "v_min_mps",
  "ay_max_g",
  "tire_temp_max_C",
  "engine_temp_max_C",
  "reliability_index",
  "pit_stops",
  "tyre_life_front_m",
  "tyre_life_rear_m",
  "track_slug",
  "spec_hash",
  "model_version",
] as const;

export type RunRecord = Pick<LapResult, (typeof NUMBERS)[number]> & {
  id: number;
  name: string;
  saved_at: string;
  spec: CarSpec;
  /** Drives as a ghost on the next lap of its track. */
  ghost: boolean;
};

export interface RecordsState {
  records: RunRecord[];
  error: string | null;
}

function usable(record: any): record is RunRecord {
  return (
    typeof record?.id === "number" &&
    typeof record.name === "string" &&
    typeof record.track_slug === "string" &&
    typeof record.lap_time_s === "number" &&
    Array.isArray(record.sector_times_s) &&
    ["power_unit", "aero", "chassis", "tires", "brakes", "cooling", "weight"].every(
      (block) => typeof record.spec?.[block] === "object",
    )
  );
}

function read(storage: KeyValueStorage): { next: number; records: RunRecord[] } {
  try {
    const stored = JSON.parse(storage.getItem(KEY) ?? "null");
    if (Array.isArray(stored?.records)) {
      const records: RunRecord[] = stored.records.filter(usable);
      const highest = Math.max(0, ...records.map((r) => r.id));
      return { next: Math.max(Number(stored.next) || 0, highest + 1), records };
    }
  } catch {
    // Unreadable text is treated as nothing saved.
  }
  return { next: 1, records: [] };
}

export interface RecordsOptions {
  storage: KeyValueStorage;
  now: () => string;
}

export function createRecords({ storage, now }: RecordsOptions) {
  const stored = read(storage);
  let next = stored.next;
  let state: RecordsState = { records: stored.records, error: null };
  const listeners = new Set<() => void>();

  function publish(changes: RecordsState): void {
    state = changes;
    listeners.forEach((listener) => listener());
  }

  function keep(records: RunRecord[]): void {
    let error: string | null = null;
    try {
      storage.setItem(KEY, JSON.stringify({ next, records }));
    } catch {
      error = "瀏覽器無法儲存紀錄，重新整理後這次的變更會消失";
    }
    publish({ records, error });
  }

  const change = (id: number, changes: Partial<RunRecord>) =>
    keep(state.records.map((r) => (r.id === id ? { ...r, ...changes } : r)));

  return {
    getState: () => state,
    subscribe(listener: () => void): () => void {
      listeners.add(listener);
      return () => void listeners.delete(listener);
    },
    add(lap: LapResult, spec: CarSpec): void {
      if (state.records.length >= MAX_RECORDS) {
        publish({ ...state, error: `最多存 ${MAX_RECORDS} 筆紀錄，請先刪除一些` });
        return;
      }
      const numbers = Object.fromEntries(NUMBERS.map((key) => [key, lap[key]]));
      const record = {
        ...numbers,
        id: next,
        name: `紀錄 ${next}`,
        saved_at: now(),
        spec: structuredClone(spec),
        ghost: false,
      } as RunRecord;
      next += 1;
      keep([...state.records, record]);
    },
    rename(id: number, name: string): void {
      if (name.trim()) change(id, { name: name.trim() });
    },
    remove(id: number): void {
      keep(state.records.filter((r) => r.id !== id));
    },
    toggleGhost(id: number): void {
      const record = state.records.find((r) => r.id === id);
      if (!record) return;
      const chosen = state.records.filter((r) => r.ghost && r.track_slug === record.track_slug);
      if (!record.ghost && chosen.length >= MAX_GHOSTS) return;
      change(id, { ghost: !record.ghost });
    },
  };
}

export type Records = ReturnType<typeof createRecords>;
