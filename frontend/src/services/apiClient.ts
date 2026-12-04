// Cliente HTTP del dashboard. Solo habla con la API REST del backend (JSON).
const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "";

export type Game = "LOL" | "CS2";

export interface Player {
  player_id: number;
  game: Game;
  nickname: string;
  region: string | null;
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

/** Error de la API con el mensaje ya apto para mostrar al usuario. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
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
    throw new ApiError(await errorMessage(response), response.status);
  }
  return (await response.json()) as T;
}

export const apiClient = {
  health: () => request<{ status: string; version: string }>("/health"),
  linkAccount: (game: Game, nickname: string) =>
    request<Player>("/players", { method: "POST", body: JSON.stringify({ game, nickname }) }),
  sync: (playerId: number) => request<SyncResult>(`/players/${playerId}/sync`, { method: "POST" }),
  analysis: (playerId: number, game: Game) =>
    request<Analysis>(`/players/${playerId}/analysis?game=${game}`),
  patches: (game: Game) => request<Patch[]>(`/patches?game=${game}`),
  evolution: (playerId: number, fromPatch: number, toPatch: number) =>
    request<PatchMetric[]>(
      `/players/${playerId}/evolution?from_patch=${fromPatch}&to_patch=${toPatch}`,
    ),
  recommendations: (playerId: number) =>
    request<Recommendation[]>(`/players/${playerId}/recommendations`),
  modelStatus: (game: Game) => request<ModelStatus>(`/models/status?game=${game}`),
};
