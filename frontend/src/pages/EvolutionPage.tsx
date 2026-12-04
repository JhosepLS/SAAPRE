import { useEffect, useState } from "react";
import EmptyState from "../components/EmptyState";
import PatchSelector from "../components/PatchSelector";
import PerformanceCharts from "../components/PerformanceCharts";
import type { PlayerData } from "../hooks/usePlayerData";
import { delta, pct } from "../lib/format";
import { apiClient, type PatchMetric, type PlayerSummary } from "../services/apiClient";

interface Props {
  player: PlayerSummary | null;
  data: PlayerData;
}

// CU-03 (RF-08, RF-13): evolución de las métricas del jugador entre parches.
export default function EvolutionPage({ player, data }: Props) {
  const { patches } = data;
  const [range, setRange] = useState<[number, number]>([0, 0]);
  const [evolution, setEvolution] = useState<PatchMetric[]>(data.evolution);
  const [error, setError] = useState("");

  useEffect(() => {
    if (patches.length > 0) setRange([patches[0].patch_id, patches[patches.length - 1].patch_id]);
    setEvolution(data.evolution);
  }, [patches, data.evolution]);

  function changeRange(from: number, to: number) {
    setRange([from, to]);
    if (!player) return;
    setError("");
    apiClient
      .evolution(player.player_id, from, to)
      .then(setEvolution)
      .catch((e: Error) => setError(e.message));
  }

  if (!player) {
    return <EmptyState title="Elige o vincula una cuenta para ver su evolución por parche" />;
  }
  if (data.noMatches) {
    return <EmptyState title={`${player.nickname} aún no tiene partidas guardadas`} />;
  }
  if (data.error) {
    return (
      <p role="alert" className="banner error">
        {data.error}
      </p>
    );
  }
  const current = data.analysis?.patch_version ?? null;
  return (
    <>
      <section className="panel range" aria-label="Rango de parches">
        <PatchSelector patches={patches} fromPatch={range[0]} toPatch={range[1]} onChange={changeRange} />
        <p className="muted small">
          Los gráficos incluyen solo los parches en los que {player.nickname} tiene partidas guardadas.
        </p>
      </section>
      {error && (
        <p role="alert" className="banner error">
          {error}
        </p>
      )}
      <PerformanceCharts data={evolution} currentPatch={current} />
      {evolution.length > 0 && (
        <section className="panel" aria-label="Métricas por parche">
          <h2>Métricas por parche</h2>
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr>
                  <th scope="col">Parche</th>
                  <th scope="col">Partidas</th>
                  <th scope="col">KDA</th>
                  <th scope="col">Winrate</th>
                  <th scope="col">Performance score</th>
                  <th scope="col">Daño por minuto</th>
                  <th scope="col">Δ score vs. anterior</th>
                </tr>
              </thead>
              <tbody>
                {evolution.map((e, i) => (
                  <tr key={e.patch_version}>
                    <th scope="row" style={{ textAlign: "left", fontWeight: 650 }}>
                      {e.patch_version}
                      {e.patch_version === current ? " (vigente)" : ""}
                    </th>
                    <td>{e.matches}</td>
                    <td>{e.kda.toFixed(2)}</td>
                    <td>{pct(e.winrate)}</td>
                    <td>{e.performance_score.toFixed(2)}</td>
                    <td>{Math.round(e.damage_per_min)}</td>
                    <td>{i === 0 ? "—" : delta(e.performance_score - evolution[i - 1].performance_score).text}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </>
  );
}
