/** The designer's state and actions. No DOM: the screen only shows the state. */
import { type Api, ApiFailure } from "../api/client";
import type {
  Car,
  CarSpec,
  CarVersion,
  ErrorDetail,
  EstimateRequest,
  EstimateResult,
  Part,
  TrackSummary,
} from "../api/types";
import { type Quote, quote } from "./budget";
import { type ExportFile, exportCarFile, parseCarFile } from "./carFile";
import { buildModules, changeValue, type Module } from "./catalog";
import { createEstimator } from "./estimator";

const PLAYER_KEY = "racebuilder.player_id";
const DEFAULT_TRACK = "composite";

export interface Failure {
  code?: string;
  message: string;
  details: ErrorDetail[];
}

export interface State {
  status: "loading" | "ready" | "error";
  parts: Part[];
  modules: Module[];
  budgetLimit: number;
  defaultCar: CarSpec | null;
  car: CarSpec | null;
  quote: Quote;
  playerId: number | null;
  cars: Car[];
  carId: number | null;
  /** The name a new car or an exported file gets. */
  carName: string;
  /** The stored version the estimate compares with; null is the example car. */
  baseVersionId: number | null;
  /** The design of that baseline. */
  baseCar: CarSpec | null;
  tracks: TrackSummary[];
  trackSlug: string;
  estimate: EstimateResult | null;
  estimating: boolean;
  estimateError: Failure | null;
  saving: boolean;
  error: Failure | null;
  canSave: boolean;
}

export interface KeyValueStorage {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

const INITIAL: State = {
  status: "loading",
  parts: [],
  modules: buildModules([]),
  budgetLimit: 0,
  defaultCar: null,
  car: null,
  quote: { total: 0, remaining: 0, over: false, invalid: [] },
  playerId: null,
  cars: [],
  carId: null,
  carName: "我的賽車",
  baseVersionId: null,
  baseCar: null,
  tracks: [],
  trackSlug: DEFAULT_TRACK,
  estimate: null,
  estimating: false,
  estimateError: null,
  saving: false,
  error: null,
  canSave: false,
};

export function asFailure(error: unknown): Failure {
  if (error instanceof ApiFailure) return error;
  return { message: error instanceof Error ? error.message : String(error), details: [] };
}

/** A car over budget, or with a part not sold, can be neither saved nor tested. */
export function buildable(quote: Quote): boolean {
  return !quote.over && quote.invalid.length === 0;
}

function canSave(state: State): boolean {
  return (
    state.status === "ready" &&
    state.playerId !== null &&
    !state.saving &&
    buildable(state.quote) &&
    // The server already refused this design as a whole.
    state.estimateError?.code !== "validation_error"
  );
}

export interface StoreOptions {
  api: Api;
  storage: KeyValueStorage;
  delayMs?: number;
}

export function createStore({ api, storage, delayMs = 250 }: StoreOptions) {
  let state = INITIAL;
  let disposed = false;
  /** A car whose first version was refused: used again, since it cannot be deleted. */
  let emptyCar: Car | null = null;
  const listeners = new Set<() => void>();

  function set(changes: Partial<State>): void {
    const next = { ...state, ...changes };
    if (next.car && (changes.car || changes.parts)) {
      next.quote = quote(next.parts, next.car, next.budgetLimit);
    }
    next.canSave = canSave(next);
    state = next;
    listeners.forEach((listener) => listener());
  }

  const estimator = createEstimator<
    { playerId: number | null; request: EstimateRequest },
    EstimateResult
  >({
    delayMs,
    send: ({ playerId, request }) => api.estimate(playerId, request),
    onResult: (estimate) => set({ estimate, estimating: false, estimateError: null }),
    onError: (error) =>
      set({ estimate: null, estimating: false, estimateError: asFailure(error) }),
  });

  function requestEstimate(): void {
    const { car, playerId, baseVersionId, trackSlug } = state;
    if (disposed || !car) return;
    if (!buildable(state.quote)) {
      estimator.cancel();
      set({ estimate: null, estimating: false, estimateError: null });
      return;
    }
    const base = baseVersionId === null ? null : { car_version_id: baseVersionId };
    estimator.request({ playerId, request: { car, base, track_slug: trackSlug } });
    set({ estimating: true });
  }

  async function restorePlayer(): Promise<void> {
    const stored = storage.getItem(PLAYER_KEY);
    if (!stored || !/^\d+$/.test(stored)) return;
    const playerId = Number(stored);
    try {
      set({ playerId, cars: await api.listCars(playerId) });
    } catch (error) {
      // 400: the server has no such player, for example after a new database.
      if (error instanceof ApiFailure && error.status === 400) storage.removeItem(PLAYER_KEY);
      else set({ playerId, error: asFailure(error) });
    }
  }

  async function init(): Promise<void> {
    try {
      const [parts, design, tracks] = await Promise.all([api.parts(), api.design(), api.tracks()]);
      const preferred = tracks.some((t) => t.slug === DEFAULT_TRACK);
      set({
        status: "ready",
        parts,
        modules: buildModules(parts),
        budgetLimit: design.budget_limit,
        defaultCar: design.default_car,
        car: design.default_car,
        baseCar: design.default_car,
        tracks,
        trackSlug: preferred ? DEFAULT_TRACK : (tracks[0]?.slug ?? DEFAULT_TRACK),
      });
    } catch (error) {
      set({ status: "error", error: asFailure(error) });
      return;
    }
    await restorePlayer();
    requestEstimate();
  }

  function setValue(path: string, raw: string): void {
    const { car, defaultCar } = state;
    if (!car || !defaultCar) return;
    const changed = changeValue(car, path, raw, defaultCar);
    if (changed === car) return;
    set({ car: changed });
    requestEstimate();
  }

  function setTrack(trackSlug: string): void {
    set({ trackSlug });
    requestEstimate();
  }

  async function createPlayer(name: string): Promise<void> {
    try {
      const player = await api.createPlayer(name);
      storage.setItem(PLAYER_KEY, String(player.id));
      set({ playerId: player.id, cars: [], error: null });
    } catch (error) {
      const failure = asFailure(error);
      const taken = error instanceof ApiFailure && error.status === 409;
      set({ error: taken ? { ...failure, message: "這個名稱已被使用，請換一個" } : failure });
    }
  }

  /** Runs one change of the stored cars at a time and reports its failure. */
  async function whileSaving(work: () => Promise<void>): Promise<void> {
    set({ saving: true, error: null });
    try {
      await work();
    } catch (error) {
      set({ error: asFailure(error) });
    } finally {
      set({ saving: false });
    }
  }

  /** A stored version becomes the design and the baseline. */
  function adopt(carId: number, version: CarVersion): void {
    const carName = state.cars.find((c) => c.id === carId)?.name ?? state.carName;
    const car = version.spec;
    set({ car, carId, carName, baseVersionId: version.id, baseCar: car, error: null });
    requestEstimate();
  }

  async function storeVersion(playerId: number, carId: number, car: CarSpec): Promise<void> {
    const version = await api.saveVersion(playerId, carId, car);
    if (emptyCar?.id === carId) emptyCar = null;
    set({ carId, baseVersionId: version.id, baseCar: car });
    requestEstimate();
  }

  async function saveAsNew(name: string): Promise<void> {
    const { playerId, car } = state;
    if (!state.canSave || playerId === null || !car) return;
    await whileSaving(async () => {
      let target = emptyCar?.name === name ? emptyCar : null;
      if (!target) {
        target = await api.createCar(playerId, name);
        set({ cars: [...state.cars, target] });
      }
      emptyCar = target;
      set({ carId: target.id });
      await storeVersion(playerId, target.id, car);
    });
  }

  async function saveVersion(): Promise<void> {
    const { playerId, car, carId } = state;
    if (!state.canSave || playerId === null || !car || carId === null) return;
    await whileSaving(() => storeVersion(playerId, carId, car));
  }

  async function load(carId: number): Promise<void> {
    const { playerId } = state;
    if (playerId === null) return;
    try {
      const versions = await api.listVersions(playerId, carId);
      const latest = versions[versions.length - 1];
      if (latest) adopt(carId, latest);
      else set({ error: { message: "這輛車還沒有版本", details: [] } });
    } catch (error) {
      set({ error: asFailure(error) });
    }
  }

  function setCarName(carName: string): void {
    set({ carName });
  }

  function exportDesign(): ExportFile | null {
    const { car, carName } = state;
    return car ? exportCarFile(carName, car) : null;
  }

  /** The file's design replaces the one on screen; nothing is stored or refused
   * for its cost. It belongs to no saved car.
   */
  function importDesign(text: string): void {
    const { defaultCar } = state;
    if (!defaultCar) return;
    try {
      const { name, car } = parseCarFile(text, defaultCar);
      const baseline = { baseVersionId: null, baseCar: defaultCar };
      set({ car, carName: name, carId: null, ...baseline, error: null });
    } catch (error) {
      set({ error: asFailure(error) });
      return;
    }
    requestEstimate();
  }

  return {
    getState: () => state,
    subscribe(listener: () => void): () => void {
      listeners.add(listener);
      return () => void listeners.delete(listener);
    },
    dispose(): void {
      disposed = true;
      estimator.cancel();
      listeners.clear();
    },
    init,
    setValue,
    setTrack,
    createPlayer,
    saveAsNew,
    saveVersion,
    load,
    setCarName,
    exportDesign,
    importDesign,
  };
}

export type Store = ReturnType<typeof createStore>;
