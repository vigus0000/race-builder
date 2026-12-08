/** Gets what a replay shows: the track, the lap of the design on screen, and
 * the ghosts. Chosen saved designs drive as ghosts (docs/decisions/0012 5);
 * without any, the car's previous version does (docs/decisions/0009 7).
 */
import type { Api } from "../api/client";
import type { CarSpec, CarVersion, LapResult, SimRequest, Track } from "../api/types";
import { asFailure, type Failure } from "../designer/store";

export interface ReplayState {
  status: "idle" | "loading" | "ready" | "error";
  track: Track | null;
  car: LapResult | null;
  ghost: LapResult | null;
  /** Which version or record the ghost is. */
  ghostLabel: string | null;
  /** Why there is no ghost, or which one is missing. */
  ghostNote: string | null;
  /** Further ghosts, shown on the map only. */
  others: { label: string; lap: LapResult }[];
  /** The design that was run. */
  spec: CarSpec | null;
  error: Failure | null;
}

const EMPTY: ReplayState = {
  status: "idle",
  track: null,
  car: null,
  ghost: null,
  ghostLabel: null,
  ghostNote: null,
  others: [],
  spec: null,
  error: null,
};

/** The same text for the same value, whatever the order of its keys. */
function canonical(value: unknown): string {
  return JSON.stringify(value, (_key, v) =>
    v && typeof v === "object" && !Array.isArray(v)
      ? Object.fromEntries(Object.entries(v).sort(([a], [b]) => (a < b ? -1 : 1)))
      : v,
  );
}

/** Whether two cars drive differently: paint does not count. */
export function sameDesign(a: CarSpec, b: CarSpec): boolean {
  return canonical({ ...a, livery: null }) === canonical({ ...b, livery: null });
}

/** The newest stored version that drives differently from the design. */
export function previousVersion(versions: CarVersion[], spec: CarSpec): CarVersion | null {
  const newestFirst = [...versions].sort((a, b) => b.version - a.version);
  return newestFirst.find((v) => !sameDesign(v.spec, spec)) ?? null;
}

export interface ReplayRequest {
  spec: CarSpec;
  playerId: number | null;
  carId: number | null;
  trackSlug: string;
  /** Saved designs to drive against, the one to compare with first. */
  ghosts?: { label: string; spec: CarSpec }[];
}

export type ReplayApi = Pick<Api, "track" | "listVersions" | "simulate">;

type Ghost = Pick<ReplayState, "ghost" | "ghostLabel" | "ghostNote" | "others">;

function noGhost(reason: string): Ghost {
  return { ghost: null, ghostLabel: null, ghostNote: `沒有幽靈車：${reason}`, others: [] };
}

export function createReplay({ api }: { api: ReplayApi }) {
  let state = EMPTY;
  /** Only the answers of the latest run are used. */
  let latest = 0;
  const listeners = new Set<() => void>();

  function set(next: ReplayState): void {
    state = next;
    listeners.forEach((listener) => listener());
  }

  async function lap(
    playerId: number | null,
    car: SimRequest["car"],
    track_slug: string,
  ): Promise<LapResult> {
    const response = await api.simulate(playerId, {
      car,
      test_type: "lap",
      fidelity: "full",
      track_slug,
    });
    return response.result as LapResult;
  }

  async function ghostOf({ spec, playerId, carId, trackSlug }: ReplayRequest): Promise<Ghost> {
    if (playerId === null || carId === null) return noGhost("這個設計還沒有已存的版本");
    let label = "上一版";
    try {
      const version = previousVersion(await api.listVersions(playerId, carId), spec);
      if (!version) return noGhost("沒有和目前設計不同的已存版本");
      label = `第 ${version.version} 版`;
      const ghost = await lap(playerId, { car_version_id: version.id }, trackSlug);
      return { ghost, ghostLabel: label, ghostNote: null, others: [] };
    } catch (error) {
      return noGhost(`${label}無法回放（${asFailure(error).message}）`);
    }
  }

  /** The laps of the chosen designs; one that cannot be run is only named. */
  async function savedGhosts({ playerId, trackSlug, ghosts = [] }: ReplayRequest): Promise<Ghost> {
    const driven: ReplayState["others"] = [];
    const failed: string[] = [];
    // One after the other: the server simulates one lap at a time anyway.
    for (const { label, spec } of ghosts) {
      try {
        driven.push({ label, lap: await lap(playerId, spec, trackSlug) });
      } catch (error) {
        failed.push(`${label}無法回放（${asFailure(error).message}）`);
      }
    }
    const [first, ...others] = driven;
    if (!first) return noGhost(failed.join("；"));
    return {
      ghost: first.lap,
      ghostLabel: first.label,
      ghostNote: failed.join("；") || null,
      others,
    };
  }

  async function run(request: ReplayRequest): Promise<void> {
    const number = ++latest;
    set({ ...EMPTY, status: "loading" });
    try {
      const track = await api.track(request.trackSlug);
      const car = await lap(request.playerId, request.spec, request.trackSlug);
      if (number !== latest) return;
      const ghost = await (request.ghosts?.length ? savedGhosts(request) : ghostOf(request));
      if (number !== latest) return;
      set({ ...EMPTY, status: "ready", track, car, spec: request.spec, ...ghost });
    } catch (error) {
      if (number === latest) set({ ...EMPTY, status: "error", error: asFailure(error) });
    }
  }

  return {
    getState: () => state,
    subscribe(listener: () => void): () => void {
      listeners.add(listener);
      return () => void listeners.delete(listener);
    },
    run,
    dispose(): void {
      latest++;
      listeners.clear();
    },
  };
}
