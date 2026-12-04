import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { PlayerData } from "../hooks/usePlayerData";
import AnalysisPage from "../pages/AnalysisPage";
import { analysis, evolution, matches, meta, player } from "./fixtures";

const data: PlayerData = {
  loading: false,
  noMatches: false,
  error: "",
  analysis,
  evolution,
  patches: [
    { patch_id: 1, version_tag: "14.19" },
    { patch_id: 2, version_tag: "14.20" },
  ],
  recommendations: [
    { rec_type: "survival", description: "Mueres más que en el parche anterior.", patch_version: "14.20" },
  ],
  matches,
};

describe("AnalysisPage (Figura 18)", () => {
  it("muestra KPIs con la variación frente al parche anterior", () => {
    render(<AnalysisPage player={player} data={data} meta={meta} />);
    const kpis = within(screen.getByLabelText("Resumen"));
    expect(kpis.getByText("3.21")).toBeInTheDocument();
    expect(kpis.getByText("55 %")).toBeInTheDocument();
    expect(kpis.getByText("62 %")).toBeInTheDocument();
    expect(kpis.getByText("▲ +0.30 vs. parche 14.19")).toBeInTheDocument(); // KDA 3.21 − 2.91
    expect(kpis.getByText("▲ +5 pp vs. parche 14.19")).toBeInTheDocument(); // winrate
    expect(kpis.getByText("▼ −0.04 vs. parche 14.19")).toBeInTheDocument(); // score 0.48 − 0.52
    expect(kpis.getByText("Predicción del modelo activo")).toBeInTheDocument();
  });

  it("dibuja los gráficos, las recomendaciones y la tabla de partidas", () => {
    render(<AnalysisPage player={player} data={data} meta={meta} />);
    expect(screen.getAllByRole("img")).toHaveLength(2);
    expect(screen.getByText("Recomendaciones para el meta 14.20")).toBeInTheDocument();
    expect(screen.getByText("Reduce tus muertes")).toBeInTheDocument();
    const table = within(screen.getByRole("table"));
    expect(table.getByText("Victoria")).toBeInTheDocument();
    expect(table.getByText("Derrota")).toBeInTheDocument();
    expect(table.getByText("8 / 2 / 5")).toBeInTheDocument();
    expect(table.queryByText(/Predicción/)).not.toBeInTheDocument(); // no se inventa la columna
  });

  it("sin parche anterior ni modelo lo dice con honestidad", () => {
    const single = { ...data, evolution: [evolution[1]], analysis: { ...analysis, win_probability: null } };
    render(<AnalysisPage player={player} data={single} meta={{ ...meta, active_model: null }} />);
    expect(screen.getAllByText("Sin parche anterior para comparar")).toHaveLength(3);
    expect(screen.getByText("—")).toBeInTheDocument();
    expect(screen.getByText("Aún no hay un modelo entrenado")).toBeInTheDocument();
  });

  it("estados vacíos: sin cuenta, sin partidas y error", () => {
    const { rerender } = render(<AnalysisPage player={null} data={data} meta={meta} />);
    expect(screen.getByText("Aún no hay una cuenta seleccionada")).toBeInTheDocument();
    rerender(<AnalysisPage player={player} data={{ ...data, analysis: null, noMatches: true }} meta={meta} />);
    expect(screen.getByText(/aún no tiene partidas guardadas/)).toBeInTheDocument();
    rerender(<AnalysisPage player={player} data={{ ...data, error: "Riot no respondió." }} meta={meta} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Riot no respondió.");
  });
});
