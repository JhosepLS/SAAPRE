import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { niceTicks } from "../components/charts";
import PerformanceCharts from "../components/PerformanceCharts";
import { evolution } from "./fixtures";

describe("PerformanceCharts", () => {
  it("dibuja líneas de KDA/score y barras de winrate, accesibles", () => {
    render(<PerformanceCharts data={evolution} currentPatch="14.20" />);
    const imgs = screen.getAllByRole("img");
    expect(imgs).toHaveLength(2);
    expect(imgs[0]).toHaveAccessibleName(/14.20 KDA 3.21, score 0.48/);
    expect(imgs[1]).toHaveAccessibleName(/14.20 55 %/);
    expect(screen.getByText("3.21")).toBeInTheDocument();
    expect(screen.getByText("55 %")).toBeInTheDocument();
    expect(screen.getByText("Parche 14.20")).toBeInTheDocument(); // marca del parche vigente
    expect(screen.getByText(/eje derecho/)).toBeInTheDocument();
  });

  it("funciona con un solo parche (un punto)", () => {
    render(<PerformanceCharts data={[evolution[0]]} />);
    expect(screen.getAllByRole("img")).toHaveLength(2);
  });

  it("explica cuando no hay datos", () => {
    render(<PerformanceCharts data={[]} />);
    expect(screen.getByText(/No hay partidas/)).toBeInTheDocument();
  });

  it("calcula marcas de eje legibles", () => {
    expect(niceTicks(4.2)).toEqual({ max: 6, ticks: [0, 2, 4, 6] });
    expect(niceTicks(0.9).ticks).toEqual([0, 0.5, 1]);
  });
});
