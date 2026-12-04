// Cliente HTTP del dashboard. Solo habla con la API REST del backend (JSON).
const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "";

export type Game = "LOL" | "CS2";
export type Region = "americas" | "europe" | "asia" | "sea";

export interface Player {
  player_id: number;
  game: Game;
  nickname: string;
  region: string | null;
}

/** Cuenta vinculada con su volumen de datos (GET /players). */
export interface PlayerSummary extends Player {
  matches: number;
  last_match_at: string | null;
}

export interface SyncResult {
  fetched: number;
  discarded: number;
  new_matches: number;
  drift_detected: string[];
}

export interface Analysis {
  player_id: number;
  patch_version: string;
  matches_analyzed: number;
  kda: number;
  winrate: number;
  performance_score: number;
  damage_per_min: number;
  deaths_per_min: number;
  win_probability: number | null;
}

export interface PatchMetric {
  patch_version: string;
  matches: number;
  kda: number;
  winrate: number;
  performance_score: number;
  damage_per_min: number;
}

export interface Recommendation {
  rec_type: string;
  description: string;
  patch_version: string;
}

export interface Patch {
  patch_id: number;
  version_tag: string;
}

/** Una partida del jugador consultado (solo sus cifras). */
export interface MatchRow {
  played_at: string;
  patch_version: string;
  win: boolean;
  kills: number;
  deaths: number;
  assists: number;
  kda: number;
  performance_score: number;
  duration_sec: number | null;
}

export interface ModelStatus {
  game: Game;
  model_id: number;
  algorithm: string;
  patch_version: string;
  accuracy: number;
  f1_score: number;
  auc_roc: number;
  meets_quality_thresholds: boolean;
  trained_at: string;
  drift_status: "monitoring" | "drift_detected";
  drift_detectors: string[];
}

export interface ModelVersion {
  model_id: number;
  version: number;
  algorithm: string;
  patch_version: string;
  accuracy: number;
  f1_score: number;
  auc_roc: number;
  meets_quality_thresholds: boolean;
  trained_at: string;
  is_active: boolean;
}

export interface DriftEvent {
  event_id: number;
  detected_at: string;
  detector: string;
  patch_version: string;
  accuracy_before: number | null;
  accuracy_after: number | null;
  model_id: number;
  retrained_model_id: number | null;
  status: "reentrenado" | "pendiente";
}

export interface QualityThresholds {
  accuracy: number;
  f1: number;
  auc_roc: number;
  min_recovery_ratio: number;
}

export interface ModelHistory {
  game: Game;
  thresholds: QualityThresholds;
  versions: ModelVersion[];
  drift_events: DriftEvent[];
}

export interface ActiveModel {
  model_id: number;
  version: number;
  algorithm: string;
  patch_version: string;
  meets_quality_thresholds: boolean;
}

/** Datos del encabezado: parche vigente y modelo activo (null si todavía no hay). */
export interface Meta {
  game: Game;
  current_patch: string | null;
  current_patch_matches: number;
  total_matches: number;
  active_model: ActiveModel | null;
  synthetic_data: boolean;
}

/** Error de la API con el mensaje ya apto para mostrar al usuario. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    /** Segundos de espera indicados por el servidor (cabecera Retry-After), si los hay. */
    readonly retryAfter: number | null = null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
    if (response.status === 422) return "Los datos enviados no son válidos.";
  } catch {
    // La respuesta no era JSON: se usa un mensaje genérico (nunca se muestra el cuerpo crudo).
  }
  return `Error ${response.status} al consultar el servidor.`;
}

function retryAfterSeconds(response: Response): number | null {
  const raw = response.headers?.get?.("Retry-After");
  const value = raw == null ? NaN : Number(raw);
  return Number.isFinite(value) && value > 0 ? Math.ceil(value) : null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE_URL}/api/v1${path}`, {
      headers: { "Content-Type": "application/json" },
      ...init,
    });
  } catch {
    throw new ApiError("No se pudo conectar con el servidor.", 0);
  }
  if (!response.ok) {
    throw new ApiError(await errorMessage(response), response.status, retryAfterSeconds(response));
  }
  return (await response.json()) as T;
}

export const apiClient = {
  health: () => request<{ status: string; version: string }>("/health"),
  meta: (game: Game) => request<Meta>(`/meta?game=${game}`),
  listPlayers: (game: Game) => request<PlayerSummary[]>(`/players?game=${game}`),
  linkAccount: (game: Game, nickname: string, region: Region = "americas") =>
    request<Player>("/players", { method: "POST", body: JSON.stringify({ game, nickname, region }) }),
  sync: (playerId: number) => request<SyncResult>(`/players/${playerId}/sync`, { method: "POST" }),
  analysis: (playerId: number, game: Game) => request<Analysis>(`/players/${playerId}/analysis?game=${game}`),
  patches: (game: Game) => request<Patch[]>(`/patches?game=${game}`),
  evolution: (playerId: number, fromPatch: number, toPatch: number) =>
    request<PatchMetric[]>(`/players/${playerId}/evolution?from_patch=${fromPatch}&to_patch=${toPatch}`),
  recommendations: (playerId: number) => request<Recommendation[]>(`/players/${playerId}/recommendations`),
  matches: (playerId: number, limit = 10) => request<MatchRow[]>(`/players/${playerId}/matches?limit=${limit}`),
  modelStatus: (game: Game) => request<ModelStatus>(`/models/status?game=${game}`),
  modelHistory: (game: Game) => request<ModelHistory>(`/models/history?game=${game}`),
};
