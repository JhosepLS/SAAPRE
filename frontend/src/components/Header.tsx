import type { KeyboardEvent } from "react";
import type { Meta } from "../services/apiClient";

export type View = "analysis" | "evolution" | "model";

const TABS: { id: View; label: string }[] = [
  { id: "analysis", label: "Análisis de rendimiento" },
  { id: "evolution", label: "Evolución por parche" },
  { id: "model", label: "Estado del modelo" },
];

interface Props {
  view: View;
  onChange: (view: View) => void;
  meta: Meta | null;
}

/** Encabezado oscuro con pestañas e insignias de parche vigente y modelo activo (Figuras 18 y 19). */
export default function Header({ view, onChange, meta }: Props) {
  function onKey(event: KeyboardEvent<HTMLDivElement>) {
    // Navegación entre pestañas con flechas (patrón WAI-ARIA de tabs).
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
    const index = TABS.findIndex((t) => t.id === view);
    const next = (index + (event.key === "ArrowRight" ? 1 : TABS.length - 1)) % TABS.length;
    onChange(TABS[next].id);
    document.getElementById(`tab-${TABS[next].id}`)?.focus();
  }

  const model = meta?.active_model ?? null;
  return (
    <header className="topbar">
      <span className="brand">SAAPRE</span>
      <div className="tabs" role="tablist" aria-label="Secciones" onKeyDown={onKey}>
        {TABS.map((tab) => (
          <button
            key={tab.id}
            id={`tab-${tab.id}`}
            role="tab"
            type="button"
            className="tab"
            aria-selected={view === tab.id}
            aria-controls="panel"
            tabIndex={view === tab.id ? 0 : -1}
            onClick={() => onChange(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>
      <div className="badges" aria-label="Estado del sistema">
        {meta?.synthetic_data && (
          <span className="badge badge-synthetic" title="La base contiene datos generados para ensayo, no partidas reales">
            Datos sintéticos de ensayo
          </span>
        )}
        <span className="badge badge-patch">Parche vigente: {meta?.current_patch ?? "—"}</span>
        {model ? (
          <span
            className="badge badge-model"
            title={
              model.meets_quality_thresholds
                ? "Cumple los umbrales de calidad"
                : "Activo, pero aún no alcanza los umbrales de calidad"
            }
          >
            <span aria-hidden="true">● </span>Modelo activo: {model.algorithm} v{model.version}
          </span>
        ) : (
          <span className="badge badge-model off">Sin modelo entrenado</span>
        )}
      </div>
    </header>
  );
}
