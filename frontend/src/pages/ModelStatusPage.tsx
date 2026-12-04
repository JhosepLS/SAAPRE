import { useEffect, useState } from "react";
import { Legend, LineChart, type Marker } from "../components/charts";
import EmptyState from "../components/EmptyState";
import { dateTime } from "../lib/format";
import { ApiError, apiClient, type ModelHistory, type ModelStatus, type ModelVersion } from "../services/apiClient";

const PURPLE = "#6a1b9a";
const f2 = (v: number | null | undefined) => (v == null ? "—" : v.toFixed(2));
const f3 = (v: number) => v.toFixed(3);

function Check({ ok }: { ok: boolean }) {
  return <span className={ok ? "pass" : "fail"}>{ok ? " · cumple" : " · no cumple"}</span>;
}

// CU-05 (RF-09, RF-14): estado del modelo activo, versiones y eventos de concept drift (Figura 19).
export default function ModelStatusPage({ reloadKey = 0 }: { reloadKey?: number }) {
  const [history, setHistory] = useState<ModelHistory | null>(null);
  const [status, setStatus] = useState<ModelStatus | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    setError("");
    Promise.all([
      apiClient.modelHistory("LOL"),
      apiClient.modelStatus("LOL").catch((e: unknown) => {
        if (e instanceof ApiError && e.status === 404) return null; // aún no hay modelo: estado vacío
        throw e;
      }),
    ])
      .then(([h, s]) => {
        if (cancelled) return;
        setHistory(h);
        setStatus(s);
      })
      .catch((e: Error) => !cancelled && setError(e.message));
    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  if (error) {
    return (
      <p role="alert" className="banner error">
        {error}
      </p>
    );
  }
  if (!history) return <p className="muted" role="status">Cargando estado del modelo…</p>;

  const { versions, drift_events: events, thresholds } = history;
  if (versions.length === 0 || !status) {
    return (
      <EmptyState title="Aún no hay un modelo entrenado">
        <p>
          Se necesitan al menos 40 partidas con variables completas (cada cuenta aporta sus partidas desde la
          sexta). Recolecta datos y entrena con <code>scripts\collect_demo.py</code>.
        </p>
        <p className="small">Detectores configurados para vigilar el modelo: ADWIN · DDM.</p>
      </EmptyState>
    );
  }

  const byId = new Map(versions.map((v) => [v.model_id, v]));
  const name = (id: number | null) => {
    const v = id == null ? undefined : byId.get(id);
    return v ? `${v.algorithm} v${v.version}` : "—";
  };
  const active: ModelVersion = byId.get(status.model_id) ?? versions[versions.length - 1];
  const okAcc = active.accuracy >= thresholds.accuracy;
  const okF1 = active.f1_score >= thresholds.f1;
  const okAuc = active.auc_roc >= thresholds.auc_roc;

  // Marcas de drift: entre el modelo evaluado y el que lo reemplazó (o sobre el evaluado si sigue pendiente).
  const index = new Map(versions.map((v, i) => [v.model_id, i]));
  const grouped = new Map<number, { detectors: string[]; patch: string }>();
  for (const e of events) {
    const i = index.get(e.model_id);
    if (i === undefined) continue;
    const at = e.retrained_model_id != null && i < versions.length - 1 ? i + 0.5 : i;
    const g = grouped.get(at) ?? { detectors: [], patch: e.patch_version };
    if (!g.detectors.includes(e.detector)) g.detectors.push(e.detector);
    grouped.set(at, g);
  }
  const markers: Marker[] = [...grouped].map(([at, g]) => ({
    at,
    label: `Drift (${g.detectors.join(", ")}) · parche ${g.patch}`,
  }));
  const minAcc = Math.min(...versions.map((v) => v.accuracy), 0.5);
  const low = Math.floor(minAcc * 10) / 10;
  const ticks = Array.from({ length: Math.round((1 - low) * 10) + 1 }, (_, k) => Number((low + k / 10).toFixed(1)));

  const latest = events.find((e) => e.accuracy_before != null && e.accuracy_after != null) ?? null;
  const recovery =
    latest && latest.accuracy_before ? (latest.accuracy_after as number) / latest.accuracy_before : null;
  const pending = events.filter((e) => e.status === "pendiente");

  return (
    <>
      <p className={`banner ${status.meets_quality_thresholds ? "ok" : "warn"}`} role="status">
        {status.meets_quality_thresholds
          ? `El modelo activo cumple los umbrales de calidad (accuracy y F1 ≥ ${thresholds.accuracy}, AUC-ROC ≥ ${thresholds.auc_roc}).`
          : `El modelo activo aún no alcanza los umbrales de calidad (accuracy y F1 ≥ ${thresholds.accuracy}, AUC-ROC ≥ ${thresholds.auc_roc}). Sus predicciones son orientativas; hacen falta más datos.`}
      </p>
      {status.drift_status === "drift_detected" && (
        <p className="banner error" role="alert">
          Concept drift detectado por {status.drift_detectors.join(", ")} y aún sin reentrenar. Conviene reentrenar el
          modelo con el parche vigente.
        </p>
      )}

      <div className="row-model">
        <section className="panel" aria-label="Modelo activo">
          <h2>Modelo activo</h2>
          <table className="kv">
            <tbody>
              <tr>
                <th scope="row">Algoritmo</th>
                <td>{active.algorithm}</td>
              </tr>
              <tr>
                <th scope="row">Versión</th>
                <td className="num">
                  v{active.version} (model_id = {active.model_id})
                </td>
              </tr>
              <tr>
                <th scope="row">Parche de entrenamiento</th>
                <td>{active.patch_version}</td>
              </tr>
              <tr>
                <th scope="row">Accuracy</th>
                <td className="num">
                  {f3(active.accuracy)}
                  <Check ok={okAcc} />
                </td>
              </tr>
              <tr>
                <th scope="row">F1-score</th>
                <td className="num">
                  {f3(active.f1_score)}
                  <Check ok={okF1} />
                </td>
              </tr>
              <tr>
                <th scope="row">AUC-ROC</th>
                <td className="num">
                  {f3(active.auc_roc)}
                  <Check ok={okAuc} />
                </td>
              </tr>
              <tr>
                <th scope="row">Entrenado el</th>
                <td className="num">
                  {dateTime(active.trained_at)} · is_active = {String(active.is_active)}
                </td>
              </tr>
            </tbody>
          </table>
        </section>

        <figure className="panel chart" style={{ margin: 0 }}>
          <h2>Accuracy por versión del modelo</h2>
          <LineChart
            categories={versions.map((v) => `v${v.version} · ${v.patch_version}`)}
            ariaLabel={`Accuracy por versión: ${versions
              .map((v) => `v${v.version} (parche ${v.patch_version}) ${v.accuracy.toFixed(2)}`)
              .join("; ")}${markers.length ? `. ${markers.map((m) => m.label).join("; ")}` : ""}`}
            left={{ min: low, max: 1, ticks, format: (v) => v.toFixed(1) }}
            series={[
              { name: "Accuracy", color: PURPLE, values: versions.map((v) => v.accuracy), format: (v) => v.toFixed(2) },
            ]}
            markers={markers}
            threshold={{ value: thresholds.accuracy, label: `umbral ${thresholds.accuracy}` }}
          />
          <Legend
            items={[
              { label: "Accuracy en el conjunto de prueba de cada versión", color: PURPLE },
              { label: "Umbral de calidad", color: "#6b7280", line: true },
              { label: "Drift detectado", color: "#b3261e", line: true },
            ]}
          />
          {/* TODO (README): la maqueta compara «modelo estático vs. adaptativo» por parche; esa serie
              requiere evaluar el modelo v1 congelado en cada parche y aún no se calcula ni se guarda. */}
        </figure>
      </div>

      <section className="kpis" aria-label="Indicadores de drift">
        <div className="kpi kpi-red">
          <span className="kpi-title">Eventos de drift registrados</span>
          <span className="kpi-value">{events.length}</span>
          <span className="kpi-sub">
            {pending.length ? `${pending.length} pendiente(s) de reentrenar` : "Histórico acumulado"}
          </span>
        </div>
        <div className="kpi kpi-amber">
          <span className="kpi-title">Accuracy antes → después del drift</span>
          <span className="kpi-value">
            {latest ? `${f2(latest.accuracy_before)} → ${f2(latest.accuracy_after)}` : "—"}
          </span>
          <span className="kpi-sub">
            {latest ? `Parche ${latest.patch_version} (evento #${latest.event_id})` : "Sin eventos resueltos todavía"}
          </span>
        </div>
        <div className="kpi kpi-green">
          <span className="kpi-title">Recuperación tras reentrenar</span>
          <span className="kpi-value">{recovery == null ? "—" : `${Math.round(recovery * 100)} %`}</span>
          <span className="kpi-sub">
            {recovery == null
              ? `Meta ≥ ${Math.round(thresholds.min_recovery_ratio * 100)} %`
              : `${f2(latest?.accuracy_after)} sobre ${f2(latest?.accuracy_before)} (meta ≥ ${Math.round(
                  thresholds.min_recovery_ratio * 100,
                )} %${recovery >= thresholds.min_recovery_ratio ? ", cumple" : ", no cumple"})`}
          </span>
        </div>
        <div className="kpi kpi-purple">
          <span className="kpi-title">Detectores activos</span>
          <span className="kpi-value text">ADWIN · DDM</span>
          <span className="kpi-sub">
            {status.drift_status === "drift_detected"
              ? `Alerta vigente: ${status.drift_detectors.join(", ")}`
              : "Monitoreo continuo sin alertas pendientes"}
          </span>
        </div>
      </section>

      <section className="panel" aria-label="Historial de eventos de drift y versiones de modelo">
        <h2>Historial de eventos de drift y versiones de modelo</h2>
        {events.length === 0 ? (
          <p className="muted">Todavía no se ha registrado ningún evento de drift.</p>
        ) : (
          <div className="table-wrap">
            <table className="data">
              <thead>
                <tr>
                  <th scope="col">Evento</th>
                  <th scope="col">Fecha de detección</th>
                  <th scope="col">Detector</th>
                  <th scope="col">Parche</th>
                  <th scope="col">Accuracy antes → después</th>
                  <th scope="col">Modelo evaluado</th>
                  <th scope="col">Modelo resultante</th>
                  <th scope="col">Estado</th>
                </tr>
              </thead>
              <tbody>
                {events.map((e) => (
                  <tr key={e.event_id}>
                    <td>#{e.event_id}</td>
                    <td>{dateTime(e.detected_at)}</td>
                    <td>{e.detector}</td>
                    <td>{e.patch_version}</td>
                    <td>
                      {f2(e.accuracy_before)} → {f2(e.accuracy_after)}
                    </td>
                    <td>{name(e.model_id)}</td>
                    <td>{name(e.retrained_model_id)}</td>
                    <td>
                      <span className={`status-pill ${e.status === "reentrenado" ? "ok" : "pending"}`}>
                        {e.status === "reentrenado" ? "Reentrenado" : "Pendiente"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <h3 style={{ fontSize: "0.98rem", margin: "18px 0 10px" }}>Versiones del modelo</h3>
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th scope="col">Versión</th>
                <th scope="col">Algoritmo</th>
                <th scope="col">Parche</th>
                <th scope="col">Accuracy</th>
                <th scope="col">F1</th>
                <th scope="col">AUC-ROC</th>
                <th scope="col">Umbrales</th>
                <th scope="col">Entrenado el</th>
                <th scope="col">Activo</th>
              </tr>
            </thead>
            <tbody>
              {[...versions].reverse().map((v) => (
                <tr key={v.model_id}>
                  <td>
                    v{v.version} (#{v.model_id})
                  </td>
                  <td>{v.algorithm}</td>
                  <td>{v.patch_version}</td>
                  <td>{f3(v.accuracy)}</td>
                  <td>{f3(v.f1_score)}</td>
                  <td>{f3(v.auc_roc)}</td>
                  <td className={v.meets_quality_thresholds ? "pass" : "fail"}>
                    {v.meets_quality_thresholds ? "Cumple" : "No cumple"}
                  </td>
                  <td>{dateTime(v.trained_at)}</td>
                  <td>{v.is_active ? "Sí" : "No"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="note">
          Cada evento corresponde a un registro de la tabla drift_events; los modelos se versionan en model_versions
          con su parche. «Antes»: accuracy del modelo evaluado sobre las partidas previas a la alerta; «después»:
          accuracy del modelo reentrenado en su conjunto de prueba.
        </p>
      </section>
    </>
  );
}
