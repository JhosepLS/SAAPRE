// Gráficos en SVG propio (sin librerías): ejes, rejilla, etiquetas de valor, marcas verticales y leyenda.

export interface Series {
  name: string;
  color: string;
  values: (number | null)[];
  format: (v: number) => string;
  axis?: "left" | "right";
  dashed?: boolean;
}

export interface Marker {
  /** Posición en el eje X: índice de categoría (admite medios, p. ej. 1.5 = entre la 2.ª y la 3.ª). */
  at: number;
  label: string;
}

interface LineProps {
  categories: string[];
  series: Series[];
  ariaLabel: string;
  left: { min: number; max: number; ticks: number[]; format: (v: number) => string; title?: string };
  right?: { min: number; max: number; ticks: number[]; format: (v: number) => string; title?: string };
  markers?: Marker[];
  threshold?: { value: number; label: string };
  width?: number;
  height?: number;
}

const PAD = { top: 30, right: 56, bottom: 36, left: 56 };

export function LineChart({
  categories,
  series,
  ariaLabel,
  left,
  right,
  markers = [],
  threshold,
  width = 760,
  height = 300,
}: LineProps) {
  const innerW = width - PAD.left - PAD.right;
  const innerH = height - PAD.top - PAD.bottom;
  const n = categories.length;
  // Margen interior: los puntos extremos (y sus etiquetas) no chocan con los ejes.
  const gutter = Math.min(60, innerW / (2 * Math.max(n, 1)));
  const span = innerW - 2 * gutter;
  const x = (i: number) => PAD.left + gutter + (n <= 1 ? span / 2 : (i * span) / (n - 1));
  const scale = (axis: { min: number; max: number }) => (v: number) =>
    PAD.top + innerH - ((Math.min(Math.max(v, axis.min), axis.max) - axis.min) / (axis.max - axis.min)) * innerH;
  const yLeft = scale(left);
  const yRight = right ? scale(right) : yLeft;
  const inset = n <= 1 ? 0 : span / (n - 1) / 2;

  return (
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={ariaLabel}>
      {left.ticks.map((t) => (
        <g key={`l${t}`}>
          <line x1={PAD.left} x2={width - PAD.right} y1={yLeft(t)} y2={yLeft(t)} className="grid-line" />
          <text x={PAD.left - 8} y={yLeft(t) + 4} textAnchor="end" className="tick">
            {left.format(t)}
          </text>
        </g>
      ))}
      {right?.ticks.map((t) => (
        <text key={`r${t}`} x={width - PAD.right + 8} y={yRight(t) + 4} className="tick">
          {right.format(t)}
        </text>
      ))}
      {left.title && (
        <text x={PAD.left - 8} y={PAD.top - 14} textAnchor="end" className="tick">
          {left.title}
        </text>
      )}
      {right?.title && (
        <text x={width - PAD.right + 8} y={PAD.top - 14} className="tick">
          {right.title}
        </text>
      )}
      <line x1={PAD.left} x2={PAD.left} y1={PAD.top} y2={PAD.top + innerH} className="axis-line" />
      <line
        x1={PAD.left}
        x2={width - PAD.right}
        y1={PAD.top + innerH}
        y2={PAD.top + innerH}
        className="axis-line"
      />
      {threshold && (
        <g>
          <line
            x1={PAD.left}
            x2={width - PAD.right}
            y1={yLeft(threshold.value)}
            y2={yLeft(threshold.value)}
            className="threshold"
          />
          {/* En el margen derecho, para no tapar los puntos del extremo. */}
          <text x={width - PAD.right + 6} y={yLeft(threshold.value) - 3} className="tick">
            <tspan x={width - PAD.right + 6}>{threshold.label}</tspan>
            <tspan x={width - PAD.right + 6} dy={14}>
              {threshold.value}
            </tspan>
          </text>
        </g>
      )}
      {markers.map((m) => {
        const mx = Math.min(Math.max(x(Math.floor(m.at)) + (m.at % 1) * 2 * inset, PAD.left), width - PAD.right);
        return (
          <g key={`${m.at}-${m.label}`}>
            <line x1={mx} x2={mx} y1={PAD.top - 6} y2={PAD.top + innerH} className="marker" />
            <text
              x={mx + (mx > width * 0.7 ? -6 : 6)}
              y={PAD.top - 10}
              textAnchor={mx > width * 0.7 ? "end" : "start"}
              className="marker-label"
            >
              {m.label}
            </text>
          </g>
        );
      })}
      {series.map((s, si) => {
        const y = s.axis === "right" ? yRight : yLeft;
        // Etiqueta arriba si es el punto más alto de su categoría; si no, debajo (evita superposiciones).
        const above = (i: number, v: number) =>
          series.every((o, oi) => {
            const ov = o.values[i];
            if (oi === si || ov == null) return true;
            const oy = (o.axis === "right" ? yRight : yLeft)(ov);
            return y(v) < oy || (y(v) === oy && si < oi);
          });
        const pts = s.values
          .map((v, i) => (v == null ? null : `${x(i)},${y(v)}`))
          .filter((p): p is string => p !== null);
        return (
          <g key={s.name}>
            {pts.length > 1 && (
              <polyline
                points={pts.join(" ")}
                fill="none"
                stroke={s.color}
                strokeWidth={3}
                strokeDasharray={s.dashed ? "8 6" : undefined}
                strokeLinejoin="round"
              />
            )}
            {s.values.map((v, i) =>
              v == null ? null : (
                <g key={i}>
                  <circle cx={x(i)} cy={y(v)} r={5.5} fill={s.color} stroke="#fff" strokeWidth={1.5} />
                  <text
                    x={x(i)}
                    y={above(i, v) ? y(v) - 11 : y(v) + 21}
                    textAnchor="middle"
                    className="value-label"
                    fill={s.color}
                  >
                    {s.format(v)}
                  </text>
                </g>
              ),
            )}
          </g>
        );
      })}
      {categories.map((c, i) => (
        <text key={c} x={x(i)} y={height - 12} textAnchor="middle" className="tick">
          {c}
        </text>
      ))}
    </svg>
  );
}

interface BarProps {
  categories: string[];
  values: number[];
  ariaLabel: string;
  format: (v: number) => string;
  max: number;
  ticks: number[];
  tickFormat: (v: number) => string;
  highlight?: number;
  reference?: { value: number; label: string };
  width?: number;
  height?: number;
}

export function BarChart({
  categories,
  values,
  ariaLabel,
  format,
  max,
  ticks,
  tickFormat,
  highlight,
  reference,
  width = 460,
  height = 300,
}: BarProps) {
  const pad = { top: 24, right: 16, bottom: 36, left: 52 };
  const innerW = width - pad.left - pad.right;
  const innerH = height - pad.top - pad.bottom;
  const slot = innerW / Math.max(values.length, 1);
  const barW = Math.min(slot * 0.55, 90);
  const y = (v: number) => pad.top + innerH - (Math.min(v, max) / max) * innerH;
  return (
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={ariaLabel}>
      {ticks.map((t) => (
        <g key={t}>
          <line x1={pad.left} x2={width - pad.right} y1={y(t)} y2={y(t)} className="grid-line" />
          <text x={pad.left - 8} y={y(t) + 4} textAnchor="end" className="tick">
            {tickFormat(t)}
          </text>
        </g>
      ))}
      <line x1={pad.left} x2={pad.left} y1={pad.top} y2={pad.top + innerH} className="axis-line" />
      <line x1={pad.left} x2={width - pad.right} y1={pad.top + innerH} y2={pad.top + innerH} className="axis-line" />
      {values.map((v, i) => {
        const cx = pad.left + slot * i + slot / 2;
        const strong = i === highlight;
        const top = y(v);
        const inside = pad.top + innerH - top > 26;
        return (
          <g key={categories[i]}>
            <rect
              x={cx - barW / 2}
              y={top}
              width={barW}
              height={pad.top + innerH - top}
              fill={strong ? "#388e3c" : "#a5d6a7"}
              stroke="#2e7d32"
              strokeWidth={1.5}
            />
            <text
              x={cx}
              y={inside ? top + 18 : top - 6}
              textAnchor="middle"
              className="value-label"
              fill={strong && inside ? "#ffffff" : "#1b5e20"}
            >
              {format(v)}
            </text>
            <text x={cx} y={height - 12} textAnchor="middle" className="tick">
              {categories[i]}
            </text>
          </g>
        );
      })}
      {reference && (
        <g>
          <line
            x1={pad.left}
            x2={width - pad.right}
            y1={y(reference.value)}
            y2={y(reference.value)}
            className="threshold"
          />
          <text x={width - pad.right} y={y(reference.value) - 6} textAnchor="end" className="tick">
            {reference.label}
          </text>
        </g>
      )}
    </svg>
  );
}

export function Legend({ items }: { items: { label: string; color: string; line?: boolean }[] }) {
  return (
    <div className="legend" aria-hidden="true">
      {items.map((it) => (
        <span key={it.label}>
          <i className={`swatch${it.line ? " line" : ""}`} style={{ background: it.color }} />
          {it.label}
        </span>
      ))}
    </div>
  );
}

/** Marcas «bonitas» para un eje entre 0 y max. */
export function niceTicks(maxValue: number, count = 3): { max: number; ticks: number[] } {
  const raw = Math.max(maxValue, 1e-9) / count;
  const magnitude = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * magnitude).find((s) => s >= raw) ?? raw;
  const max = Math.ceil(maxValue / step) * step || step;
  const ticks: number[] = [];
  for (let t = 0; t <= max + step / 2; t += step) ticks.push(Number(t.toFixed(6)));
  return { max, ticks };
}
