import { useCallback, useEffect, useState } from "react";
import AccountLinkForm from "../components/AccountLinkForm";
import PatchSelector from "../components/PatchSelector";
import PerformanceCharts from "../components/PerformanceCharts";
import Recommendations from "../components/Recommendations";
import {
  apiClient,
  type Analysis,
  type Patch,
  type PatchMetric,
  type Player,
  type Recommendation,
} from "../services/apiClient";

const pct = (v: number) => `${Math.round(v * 100)}%`;

// CU-01 / CU-02 / CU-03 / CU-04 (RF-08, RF-10, RF-13)
export default function AnalysisPage() {
  const [player, setPlayer] = useState<Player | null>(null);
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [patches, setPatches] = useState<Patch[]>([]);
  const [range, setRange] = useState<[number, number]>([0, 0]);
  const [evolution, setEvolution] = useState<PatchMetric[]>([]);
  const [recs, setRecs] = useState<Recommendation[]>([]);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [syncing, setSyncing] = useState(false);

  const loadAll = useCallback(async (p: Player) => {
    setError("");
    setAnalysis(null);
    setEvolution([]);
    setRecs([]);
    try {
      const list = await apiClient.patches(p.game);
      setPatches(list);
      if (list.length > 0) {
        setRange([list[0].patch_id, list[list.length - 1].patch_id]);
      }
      const [a, r] = await Promise.all([apiClient.analysis(p.player_id, p.game), apiClient.recommendations(p.player_id)]);
      setAnalysis(a);
      setRecs(r);
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);

  useEffect(() => {
    if (player) void loadAll(player);
  }, [player, loadAll]);

  useEffect(() => {
    if (!player || range[0] === 0) return;
    apiClient
      .evolution(player.player_id, range[0], range[1])
      .then(setEvolution)
      .catch((e: Error) => setError(e.message));
  }, [player, range]);

  async function sync() {
    if (!player) return;
    setSyncing(true);
    setNotice("");
    setError("");
    try {
      const result = await apiClient.sync(player.player_id);
      setNotice(
        `Se descargaron ${result.fetched} partidas (${result.new_matches} nuevas).` +
          (result.drift_detected.length ? ` Alerta de drift: ${result.drift_detected.join(", ")}.` : ""),
      );
      await loadAll(player);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSyncing(false);
    }
  }

  return (
    <main>
      <h1>Análisis de rendimiento</h1>
      <AccountLinkForm onLinked={setPlayer} />

      {player && (
        <>
          <div className="card form-row">
            <p className="grow">
              Jugador: <strong>{player.nickname}</strong>
            </p>
            <button onClick={sync} disabled={syncing}>
              {syncing ? "Actualizando…" : "Actualizar partidas"}
            </button>
          </div>
          {notice && <p role="status">{notice}</p>}
          {error && (
            <p role="alert" className="error">
              {error}
            </p>
          )}

          {analysis && (
            <section aria-label="Resumen" className="grid">
              <div className="card stat">
                <span>KDA</span>
                <strong>{analysis.kda.toFixed(2)}</strong>
              </div>
              <div className="card stat">
                <span>Victorias</span>
                <strong>{pct(analysis.winrate)}</strong>
              </div>
              <div className="card stat">
                <span>Desempeño</span>
                <strong>{analysis.performance_score.toFixed(2)}</strong>
              </div>
              <div className="card stat">
                <span>Prob. de ganar la próxima</span>
                <strong>{analysis.win_probability === null ? "—" : pct(analysis.win_probability)}</strong>
              </div>
              <p className="muted full">
                Parche {analysis.patch_version} · {analysis.matches_analyzed} partidas · daño/min{" "}
                {Math.round(analysis.damage_per_min)}
                {analysis.win_probability === null && " · la predicción aparece cuando el administrador entrena un modelo"}
              </p>
            </section>
          )}

          <PatchSelector
            patches={patches}
            fromPatch={range[0]}
            toPatch={range[1]}
            onChange={(from, to) => setRange([from, to])}
          />
          {analysis && <PerformanceCharts data={evolution} />}
          <Recommendations items={recs} />
        </>
      )}
    </main>
  );
}
