import type { Recommendation } from "../services/apiClient";

const LABELS: Record<string, string> = {
  survival: "Supervivencia",
  kda: "KDA",
  patch_adaptation: "Adaptación al parche",
  consistency: "Consistencia",
  form: "Forma reciente",
  maintain: "Mantener",
  more_data: "Más datos",
};

// CU-04 / RF-12
export default function Recommendations({ items }: { items: Recommendation[] }) {
  if (items.length === 0) return null;
  return (
    <section aria-label="Recomendaciones" className="card">
      <h2>Recomendaciones</h2>
      <ul>
        {items.map((r, i) => (
          <li key={`${r.rec_type}-${i}`}>
            <strong>{LABELS[r.rec_type] ?? r.rec_type}</strong> · parche {r.patch_version}
            <br />
            {r.description}
          </li>
        ))}
      </ul>
    </section>
  );
}
