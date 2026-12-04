import type { Recommendation } from "../services/apiClient";

const LABELS: Record<string, string> = {
  survival: "Reduce tus muertes",
  kda: "Mejora tu KDA",
  patch_adaptation: "Adáptate al parche",
  consistency: "Busca consistencia",
  form: "Cuida tu forma reciente",
  maintain: "Mantén lo que funciona",
  more_data: "Juega más partidas para afinar el análisis",
};

// CU-04 / RF-12: recomendaciones como tarjetas ámbar con título y texto.
export default function Recommendations({ items, patch }: { items: Recommendation[]; patch?: string }) {
  return (
    <section aria-label="Recomendaciones" className="panel">
      <h2>Recomendaciones{patch ? ` para el meta ${patch}` : ""}</h2>
      {items.length === 0 ? (
        <p className="muted">Sin recomendaciones por ahora.</p>
      ) : (
        <ul className="recs">
          {items.map((r, i) => (
            <li key={`${r.rec_type}-${i}`} className="rec">
              <strong className="rec-title">{LABELS[r.rec_type] ?? r.rec_type}</strong>
              <p>{r.description}</p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
