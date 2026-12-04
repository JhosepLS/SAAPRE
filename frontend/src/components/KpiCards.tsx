import { delta, pct } from "../lib/format";
import type { Analysis, PatchMetric } from "../services/apiClient";

interface Props {
  analysis: Analysis;
  /** Evolución completa del jugador: se compara el último parche con el anterior. */
  evolution: PatchMetric[];
  hasModel: boolean;
}

// RF-07 / RF-11: indicadores del parche vigente del jugador y variación frente al parche anterior.
export default function KpiCards({ analysis, evolution, hasModel }: Props) {
  const index = evolution.findIndex((e) => e.patch_version === analysis.patch_version);
  const previous = index > 0 ? evolution[index - 1] : null;
  const vs = previous ? ` vs. parche ${previous.patch_version}` : "";
  const noPrevious = "Sin parche anterior para comparar";

  const kda = previous ? delta(analysis.kda - previous.kda, 2) : null;
  const win = previous ? delta((analysis.winrate - previous.winrate) * 100, 0, " pp") : null;
  const score = previous ? delta(analysis.performance_score - previous.performance_score, 2) : null;

  let probabilityNote = "Predicción del modelo activo";
  if (analysis.win_probability === null) {
    probabilityNote = hasModel
      ? "Se necesitan al menos 5 partidas del jugador"
      : "Aún no hay un modelo entrenado";
  }

  return (
    <section aria-label="Resumen" className="kpis">
      <div className="kpi kpi-blue">
        <span className="kpi-title">KDA promedio</span>
        <span className="kpi-value">{analysis.kda.toFixed(2)}</span>
        <span className="kpi-sub">{kda ? `${kda.text}${vs}` : noPrevious}</span>
      </div>
      <div className="kpi kpi-green">
        <span className="kpi-title">Winrate</span>
        <span className="kpi-value">{pct(analysis.winrate)}</span>
        <span className="kpi-sub">{win ? `${win.text}${vs}` : noPrevious}</span>
      </div>
      <div className="kpi kpi-amber">
        <span className="kpi-title">Performance score</span>
        <span className="kpi-value">{analysis.performance_score.toFixed(2)}</span>
        <span className="kpi-sub">{score ? `${score.text}${vs}` : noPrevious}</span>
      </div>
      <div className="kpi kpi-purple">
        <span className="kpi-title">Probabilidad de victoria (próxima partida)</span>
        <span className="kpi-value">{analysis.win_probability === null ? "—" : pct(analysis.win_probability)}</span>
        <span className="kpi-sub">{probabilityNote}</span>
      </div>
    </section>
  );
}
