import type { PatchMetric } from "../services/apiClient";
import { BarChart, Legend, LineChart, niceTicks } from "./charts";

const BLUE = "#1565c0";
const AMBER = "#e08600";

interface Props {
  data: PatchMetric[];
  /** Parche vigente: se marca con una línea vertical. */
  currentPatch?: string | null;
}

// RF-08: evolución del KDA y del performance score por parche (líneas).
export function EvolutionLineChart({ data, currentPatch }: Props) {
  const labels = data.map((d) => d.patch_version);
  const kda = niceTicks(Math.max(...data.map((d) => d.kda), 1));
  const markIndex = currentPatch ? labels.indexOf(currentPatch) : -1;
  return (
    <figure className="panel chart" style={{ margin: 0 }}>
      <h2>Evolución de KDA y performance score por parche</h2>
      <LineChart
        categories={labels}
        ariaLabel={`KDA y performance score por parche: ${data
          .map((d) => `${d.patch_version} KDA ${d.kda.toFixed(2)}, score ${d.performance_score.toFixed(2)}`)
          .join("; ")}`}
        left={{ min: 0, max: kda.max, ticks: kda.ticks, format: (v) => String(Number(v.toFixed(2))), title: "KDA" }}
        right={{ min: 0, max: 1, ticks: [0, 0.5, 1], format: (v) => v.toFixed(1), title: "Score" }}
        series={[
          { name: "KDA", color: BLUE, values: data.map((d) => d.kda), format: (v) => v.toFixed(2) },
          {
            name: "Performance score",
            color: AMBER,
            axis: "right",
            values: data.map((d) => d.performance_score),
            format: (v) => v.toFixed(2),
          },
        ]}
        markers={markIndex >= 0 ? [{ at: markIndex, label: `Parche ${currentPatch}` }] : []}
      />
      <Legend
        items={[
          { label: "KDA (eje izquierdo)", color: BLUE },
          { label: "Performance score, 0 a 1 (eje derecho)", color: AMBER },
        ]}
      />
    </figure>
  );
}

// RF-08: tasa de victorias por parche (barras); el parche vigente va en color intenso.
export function WinrateBarChart({ data, currentPatch }: Props) {
  const labels = data.map((d) => d.patch_version);
  const highlight = currentPatch && labels.includes(currentPatch) ? labels.indexOf(currentPatch) : labels.length - 1;
  return (
    <figure className="panel chart" style={{ margin: 0 }}>
      <h2>Winrate por parche</h2>
      <BarChart
        categories={labels}
        values={data.map((d) => d.winrate)}
        ariaLabel={`Winrate por parche: ${data.map((d) => `${d.patch_version} ${Math.round(d.winrate * 100)} %`).join("; ")}`}
        format={(v) => `${Math.round(v * 100)} %`}
        max={1}
        ticks={[0, 0.25, 0.5, 0.75, 1]}
        tickFormat={(v) => `${Math.round(v * 100)} %`}
        highlight={highlight}
        reference={{ value: 0.5, label: "50 %" }}
      />
      <p className="small muted" style={{ paddingLeft: 8 }}>
        Partidas por parche: {data.map((d) => `${d.patch_version} (${d.matches})`).join(" · ")}
      </p>
    </figure>
  );
}

export default function PerformanceCharts({ data, currentPatch }: Props) {
  if (data.length === 0) {
    return <p className="empty">No hay partidas en el rango de parches elegido.</p>;
  }
  return (
    <section aria-label="Rendimiento por parche" className="row-charts">
      <EvolutionLineChart data={data} currentPatch={currentPatch} />
      <WinrateBarChart data={data} currentPatch={currentPatch} />
    </section>
  );
}
