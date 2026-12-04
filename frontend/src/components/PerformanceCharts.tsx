import type { PatchMetric } from "../services/apiClient";

interface SeriesProps {
  title: string;
  labels: string[];
  values: number[];
  format: (v: number) => string;
  max?: number;
}

const W = 300;
const H = 120;
const PAD = 24;

/** Línea simple en SVG: sin librerías externas, para mantener pocas dependencias. */
function Series({ title, labels, values, format, max }: SeriesProps) {
  const top = max ?? Math.max(...values, 1);
  const x = (i: number) => (values.length === 1 ? W / 2 : PAD + (i * (W - 2 * PAD)) / (values.length - 1));
  const y = (v: number) => H - PAD - (Math.min(v, top) / top) * (H - 2 * PAD);
  const points = values.map((v, i) => `${x(i)},${y(v)}`).join(" ");
  return (
    <figure className="card chart">
      <figcaption>{title}</figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${title} por parche`}>
        <line x1={PAD} y1={H - PAD} x2={W - PAD} y2={H - PAD} className="axis" />
        {values.length > 1 && <polyline points={points} className="line" fill="none" />}
        {values.map((v, i) => (
          <g key={labels[i]}>
            <circle cx={x(i)} cy={y(v)} r={4} className="dot" />
            <text x={x(i)} y={y(v) - 8} textAnchor="middle" className="value">
              {format(v)}
            </text>
            <text x={x(i)} y={H - 6} textAnchor="middle" className="tick">
              {labels[i]}
            </text>
          </g>
        ))}
      </svg>
    </figure>
  );
}

// RF-08: KDA, winrate y puntaje de desempeño por parche.
export default function PerformanceCharts({ data }: { data: PatchMetric[] }) {
  if (data.length === 0) {
    return <p className="muted">No hay partidas en el rango de parches elegido.</p>;
  }
  const labels = data.map((d) => d.patch_version);
  return (
    <section aria-label="Rendimiento" className="grid">
      <Series title="KDA" labels={labels} values={data.map((d) => d.kda)} format={(v) => v.toFixed(2)} />
      <Series
        title="Tasa de victorias"
        labels={labels}
        values={data.map((d) => d.winrate)}
        format={(v) => `${Math.round(v * 100)}%`}
        max={1}
      />
      <Series
        title="Puntaje de desempeño"
        labels={labels}
        values={data.map((d) => d.performance_score)}
        format={(v) => v.toFixed(2)}
        max={1}
      />
    </section>
  );
}
