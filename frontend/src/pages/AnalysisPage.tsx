import EmptyState from "../components/EmptyState";
import KpiCards from "../components/KpiCards";
import MatchesTable from "../components/MatchesTable";
import PerformanceCharts from "../components/PerformanceCharts";
import Recommendations from "../components/Recommendations";
import type { PlayerData } from "../hooks/usePlayerData";
import type { Meta, PlayerSummary } from "../services/apiClient";

interface Props {
  player: PlayerSummary | null;
  data: PlayerData;
  meta: Meta | null;
}

// CU-02 / CU-04 (RF-07, RF-08, RF-11, RF-12): Figura 18.
export default function AnalysisPage({ player, data, meta }: Props) {
  if (!player) {
    return (
      <EmptyState title="Aún no hay una cuenta seleccionada">
        <p>Escribe un Riot ID (Nombre#TAG), elige la región y pulsa «Analizar».</p>
      </EmptyState>
    );
  }
  if (data.error) {
    return (
      <p role="alert" className="banner error">
        {data.error}
      </p>
    );
  }
  if (data.noMatches) {
    return (
      <EmptyState title={`${player.nickname} aún no tiene partidas guardadas`}>
        <p>Pulsa «Actualizar partidas» para descargar sus últimas partidas de la Grieta del Invocador.</p>
      </EmptyState>
    );
  }
  if (!data.analysis) {
    return <p className="muted" role="status">Cargando análisis…</p>;
  }
  return (
    <>
      <KpiCards analysis={data.analysis} evolution={data.evolution} hasModel={!!meta?.active_model} />
      <PerformanceCharts data={data.evolution} currentPatch={data.analysis.patch_version} />
      <div className="row-bottom">
        <Recommendations items={data.recommendations} patch={data.analysis.patch_version} />
        <MatchesTable matches={data.matches} />
      </div>
    </>
  );
}
