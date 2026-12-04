import { useEffect, useState } from "react";
import { apiClient, type ModelStatus } from "../services/apiClient";

// CU-05 (RF-14): estado del modelo activo, del parche vigente y de la detección de drift.
export default function ModelStatusPage() {
  const [status, setStatus] = useState<ModelStatus | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiClient
      .modelStatus("LOL")
      .then(setStatus)
      .catch((e: Error) => setError(e.message));
  }, []);

  return (
    <main>
      <h1>Estado del modelo</h1>
      {error && <p role="alert" className="muted">{error}</p>}
      {status && (
        <>
          <section aria-label="Modelo activo" className="grid">
            <div className="card stat">
              <span>Algoritmo</span>
              <strong>{status.algorithm}</strong>
            </div>
            <div className="card stat">
              <span>Parche del modelo</span>
              <strong>{status.patch_version}</strong>
            </div>
            <div className="card stat">
              <span>Accuracy</span>
              <strong>{status.accuracy.toFixed(3)}</strong>
            </div>
            <div className="card stat">
              <span>F1</span>
              <strong>{status.f1_score.toFixed(3)}</strong>
            </div>
            <div className="card stat">
              <span>AUC-ROC</span>
              <strong>{status.auc_roc.toFixed(3)}</strong>
            </div>
            <div className={`card stat ${status.drift_status === "drift_detected" ? "alert" : "ok"}`}>
              <span>Concept drift</span>
              <strong>{status.drift_status === "drift_detected" ? "Detectado" : "Sin alertas"}</strong>
            </div>
          </section>
          {status.drift_detectors.length > 0 && (
            <p role="status">Detectores que dispararon: {status.drift_detectors.join(", ")}. Conviene reentrenar.</p>
          )}
          <p className="muted">
            {status.meets_quality_thresholds
              ? "El modelo cumple los umbrales de calidad (accuracy y F1 ≥ 0,75; AUC ≥ 0,80)."
              : "El modelo aún no alcanza los umbrales de calidad (accuracy y F1 ≥ 0,75; AUC ≥ 0,80)."}
          </p>
        </>
      )}
    </main>
  );
}
