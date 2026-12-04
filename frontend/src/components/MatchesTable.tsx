import { shortDateTime } from "../lib/format";
import type { MatchRow } from "../services/apiClient";

// Últimas partidas analizadas del jugador (solo sus propias cifras; RNF-07).
// TODO (README): la maqueta incluye una columna «Predicción» por partida; el sistema solo guarda la
// predicción de la PRÓXIMA partida, así que no se muestra una columna que no existe en la base.
export default function MatchesTable({ matches }: { matches: MatchRow[] }) {
  return (
    <section aria-label="Últimas partidas analizadas" className="panel">
      <h2>Últimas partidas analizadas</h2>
      {matches.length === 0 ? (
        <p className="muted">Aún no hay partidas guardadas para esta cuenta.</p>
      ) : (
        <div className="table-wrap">
          <table className="data">
            <thead>
              <tr>
                <th scope="col">Fecha</th>
                <th scope="col">Parche</th>
                <th scope="col">Resultado</th>
                <th scope="col">K / D / A</th>
                <th scope="col">KDA</th>
                <th scope="col">Score</th>
              </tr>
            </thead>
            <tbody>
              {matches.map((m) => (
                <tr key={`${m.played_at}-${m.kills}-${m.deaths}`}>
                  <td>{shortDateTime(m.played_at)}</td>
                  <td>{m.patch_version}</td>
                  <td className={m.win ? "win" : "loss"}>{m.win ? "Victoria" : "Derrota"}</td>
                  <td>
                    {m.kills} / {m.deaths} / {m.assists}
                  </td>
                  <td>{m.kda.toFixed(1)}</td>
                  <td>{m.performance_score.toFixed(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
