import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import PerformanceCharts from "../components/PerformanceCharts";

const data = [
  { patch_version: "14.19", matches: 60, kda: 2.5, winrate: 0.5, performance_score: 0.41, damage_per_min: 500 },
  { patch_version: "14.20", matches: 40, kda: 3.1, winrate: 0.6, performance_score: 0.52, damage_per_min: 560 },
];

describe("PerformanceCharts", () => {
  it("dibuja una gráfica por métrica con los parches en el eje", () => {
    render(<PerformanceCharts data={data} />);
    expect(screen.getAllByRole("img")).toHaveLength(3);
    expect(screen.getAllByText("14.19")).toHaveLength(3);
    expect(screen.getByText("3.10")).toBeInTheDocument(); // KDA del parche 14.20
    expect(screen.getByText("60%")).toBeInTheDocument(); // winrate del parche 14.20
  });

  it("funciona con un solo parche (un punto)", () => {
    render(<PerformanceCharts data={[data[0]]} />);
    expect(screen.getAllByRole("img")).toHaveLength(3);
  });

  it("explica cuando no hay datos", () => {
    render(<PerformanceCharts data={[]} />);
    expect(screen.getByText(/No hay partidas/)).toBeInTheDocument();
  });
});
