import { useEffect, useState } from "react";
import {
  ApiError,
  apiClient,
  type Analysis,
  type MatchRow,
  type Patch,
  type PatchMetric,
  type PlayerSummary,
  type Recommendation,
} from "../services/apiClient";

export interface PlayerData {
  loading: boolean;
  /** true si la cuenta aún no tiene partidas guardadas (la API responde 404 en /analysis). */
  noMatches: boolean;
  error: string;
  analysis: Analysis | null;
  evolution: PatchMetric[];
  patches: Patch[];
  recommendations: Recommendation[];
  matches: MatchRow[];
}

const EMPTY: PlayerData = {
  loading: false,
  noMatches: false,
  error: "",
  analysis: null,
  evolution: [],
  patches: [],
  recommendations: [],
  matches: [],
};

/** Carga todo lo que el dashboard muestra de una cuenta. `reloadKey` fuerza una recarga (tras sincronizar). */
export function usePlayerData(player: PlayerSummary | null, reloadKey: number): PlayerData {
  const [data, setData] = useState<PlayerData>(EMPTY);

  useEffect(() => {
    if (!player) {
      setData(EMPTY);
      return;
    }
    let cancelled = false;
    setData((d) => ({ ...d, loading: true, error: "" }));
    (async () => {
      try {
        const analysis = await apiClient.analysis(player.player_id, player.game);
        const [patches, recommendations, matches] = await Promise.all([
          apiClient.patches(player.game),
          apiClient.recommendations(player.player_id),
          apiClient.matches(player.player_id, 10),
        ]);
        const evolution =
          patches.length > 0
            ? await apiClient.evolution(player.player_id, patches[0].patch_id, patches[patches.length - 1].patch_id)
            : [];
        if (!cancelled) {
          setData({ ...EMPTY, analysis, patches, recommendations, matches, evolution });
        }
      } catch (e) {
        if (cancelled) return;
        if (e instanceof ApiError && e.status === 404) {
          setData({ ...EMPTY, noMatches: true });
        } else {
          setData({ ...EMPTY, error: (e as Error).message });
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [player?.player_id, player?.game, reloadKey]); // eslint-disable-line react-hooks/exhaustive-deps

  return data;
}
