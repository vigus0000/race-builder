/** The requests the designer and the replay send. Errors follow docs/contract.md section 9.2. */
import type {
  Car,
  CarSpec,
  CarVersion,
  DesignSetup,
  ErrorDetail,
  EstimateRequest,
  EstimateResult,
  Part,
  Player,
  SimRequest,
  SimResponse,
  Track,
  TrackSummary,
} from "./types";

export class ApiFailure extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details: ErrorDetail[],
  ) {
    super(message);
    this.name = "ApiFailure";
  }
}

export type Fetch = (url: string, init?: RequestInit) => Promise<Response>;

export function createApi(fetchFn: Fetch = (url, init) => fetch(url, init)) {
  async function send<T>(url: string, playerId: number | null = null, body?: unknown): Promise<T> {
    const headers: Record<string, string> = {};
    const init: RequestInit = { headers };
    if (playerId !== null) headers["X-Player-Id"] = String(playerId);
    if (body !== undefined) {
      headers["Content-Type"] = "application/json";
      init.method = "POST";
      init.body = JSON.stringify(body);
    }
    const response = await fetchFn(url, init);
    if (response.ok) return (await response.json()) as T;
    // A proxy or a crashed server may answer without the contract's body.
    const error = await response.json().then(
      (data) => data?.error,
      () => undefined,
    );
    throw new ApiFailure(
      response.status,
      error?.code ?? "internal_error",
      error?.message ?? `伺服器回應 ${response.status}`,
      error?.details ?? [],
    );
  }

  return {
    parts: () => send<Part[]>("/api/parts"),
    design: () => send<DesignSetup>("/api/design"),
    tracks: () => send<TrackSummary[]>("/api/tracks"),
    track: (slug: string) => send<Track>(`/api/tracks/${encodeURIComponent(slug)}`),
    createPlayer: (name: string) => send<Player>("/api/players", null, { name }),
    listCars: (playerId: number) => send<Car[]>("/api/cars", playerId),
    createCar: (playerId: number, name: string) => send<Car>("/api/cars", playerId, { name }),
    listVersions: (playerId: number, carId: number) =>
      send<CarVersion[]>(`/api/cars/${carId}/versions`, playerId),
    saveVersion: (playerId: number, carId: number, spec: CarSpec) =>
      send<CarVersion>(`/api/cars/${carId}/versions`, playerId, spec),
    estimate: (playerId: number | null, request: EstimateRequest) =>
      send<EstimateResult>("/api/estimate", playerId, request),
    simulate: (playerId: number | null, request: SimRequest) =>
      send<SimResponse>("/api/simulate", playerId, request),
  };
}

export type Api = ReturnType<typeof createApi>;
