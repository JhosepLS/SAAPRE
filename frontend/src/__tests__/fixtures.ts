import type {
  Analysis,
  MatchRow,
  Meta,
  ModelHistory,
  ModelStatus,
  PatchMetric,
  PlayerSummary,
} from "../services/apiClient";

export const player: PlayerSummary = {
  player_id: 1, game: "LOL", nickname: "Jugador#LAN1", region: "americas", matches: 100,
  last_match_at: "2026-09-27T21:05:00",
};

export const analysis: Analysis = {
  player_id: 1, patch_version: "14.20", matches_analyzed: 40, kda: 3.21, winrate: 0.55,
  performance_score: 0.48, damage_per_min: 612.4, deaths_per_min: 0.14, win_probability: 0.62,
};

export const evolution: PatchMetric[] = [
  { patch_version: "14.19", matches: 60, kda: 2.91, winrate: 0.5, performance_score: 0.52, damage_per_min: 590 },
  { patch_version: "14.20", matches: 40, kda: 3.21, winrate: 0.55, performance_score: 0.48, damage_per_min: 612 },
];

export const matches: MatchRow[] = [
  { played_at: "2026-09-27T21:05:00", patch_version: "14.20", win: true, kills: 8, deaths: 2, assists: 5,
    kda: 6.5, performance_score: 0.81, duration_sec: 1800 },
  { played_at: "2026-09-27T19:40:00", patch_version: "14.20", win: false, kills: 2, deaths: 6, assists: 4,
    kda: 1.0, performance_score: 0.35, duration_sec: 1700 },
];

export const meta: Meta = {
  game: "LOL", current_patch: "14.20", current_patch_matches: 40, total_matches: 100,
  active_model: { model_id: 2, version: 2, algorithm: "XGBoost", patch_version: "14.20", meets_quality_thresholds: false },
  synthetic_data: false,
};

export const status: ModelStatus = {
  game: "LOL", model_id: 2, algorithm: "XGBoost", patch_version: "14.20", accuracy: 0.712, f1_score: 0.69,
  auc_roc: 0.78, meets_quality_thresholds: false, trained_at: "2026-10-30T12:00:00", drift_status: "monitoring",
  drift_detectors: [],
};

export const history: ModelHistory = {
  game: "LOL",
  thresholds: { accuracy: 0.75, f1: 0.75, auc_roc: 0.8, min_recovery_ratio: 0.8 },
  versions: [
    { model_id: 1, version: 1, algorithm: "Random Forest", patch_version: "14.19", accuracy: 0.78, f1_score: 0.77,
      auc_roc: 0.82, meets_quality_thresholds: true, trained_at: "2026-10-01T12:00:00", is_active: false },
    { model_id: 2, version: 2, algorithm: "XGBoost", patch_version: "14.20", accuracy: 0.712, f1_score: 0.69,
      auc_roc: 0.78, meets_quality_thresholds: false, trained_at: "2026-10-30T12:00:00", is_active: true },
  ],
  drift_events: [
    { event_id: 7, detected_at: "2026-10-20T10:42:00", detector: "ADWIN", patch_version: "14.20",
      accuracy_before: 0.8, accuracy_after: 0.712, model_id: 1, retrained_model_id: 2, status: "reentrenado" },
  ],
};
