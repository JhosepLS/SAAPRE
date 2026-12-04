import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import AnalysisPage from "../pages/AnalysisPage";
import { ApiError, apiClient } from "../services/apiClient";

vi.mock("../services/apiClient", async (importOriginal) => {
  const original = await importOriginal<typeof import("../services/apiClient")>();
  return {
    ...original,
    apiClient: {
      linkAccount: vi.fn(),
      sync: vi.fn(),
      analysis: vi.fn(),
      patches: vi.fn(),
      evolution: vi.fn(),
      recommendations: vi.fn(),
    },
  };
});

const api = vi.mocked(apiClient);
const player = { player_id: 1, game: "LOL" as const, nickname: "Jugador#LAN1", region: "americas" };
const analysis = {
  player_id: 1, patch_version: "14.20", matches_analyzed: 40, kda: 3.21, winrate: 0.55,
  performance_score: 0.48, damage_per_min: 612.4, deaths_per_min: 0.14, win_probability: 0.62,
};
const evolution = [
  { patch_version: "14.19", matches: 60, kda: 2.9, winrate: 0.5, performance_score: 0.44, damage_per_min: 590 },
  { patch_version: "14.20", matches: 40, kda: 3.21, winrate: 0.55, performance_score: 0.48, damage_per_min: 612 },
];

beforeEach(() => {
  vi.clearAllMocks();
  api.linkAccount.mockResolvedValue(player);
  api.patches.mockResolvedValue([{ patch_id: 1, version_tag: "14.19" }, { patch_id: 2, version_tag: "14.20" }]);
  api.analysis.mockResolvedValue(analysis);
  api.recommendations.mockResolvedValue([
    { rec_type: "maintain", description: "Tu desempeño en el parche 14.20 es estable.", patch_version: "14.20" },
  ]);
  api.evolution.mockResolvedValue(evolution);
});

const summary = async () => within(await screen.findByLabelText("Resumen"));

async function link() {
  render(<AnalysisPage />);
  await userEvent.type(screen.getByPlaceholderText("Nombre#TAG"), "Jugador#LAN1");
  await userEvent.click(screen.getByRole("button", { name: "Vincular" }));
}

describe("AnalysisPage (front y back en armonía)", () => {
  it("vincula la cuenta y muestra resumen, gráficos y recomendaciones", async () => {
    await link();
    const resumen = await summary();
    expect(resumen.getByText("3.21")).toBeInTheDocument(); // KDA del resumen
    expect(resumen.getByText("62%")).toBeInTheDocument(); // probabilidad de ganar
    expect(screen.getByText(/Parche 14.20 · 40 partidas/)).toBeInTheDocument();
    await waitFor(() => expect(screen.getAllByRole("img")).toHaveLength(3));
    expect(screen.getByText(/es estable/)).toBeInTheDocument();
    expect(api.evolution).toHaveBeenCalledWith(1, 1, 2); // rango completo por defecto
  });

  it("cambiar el rango de parches vuelve a consultar la evolución", async () => {
    await link();
    await summary();
    await userEvent.selectOptions(screen.getByLabelText("Desde el parche"), "2");
    await waitFor(() => expect(api.evolution).toHaveBeenLastCalledWith(1, 2, 2));
  });

  it("sin modelo entrenado muestra un guion en la predicción", async () => {
    api.analysis.mockResolvedValue({ ...analysis, win_probability: null });
    await link();
    expect(await screen.findByText("—")).toBeInTheDocument();
    expect(screen.getByText(/administrador entrena un modelo/)).toBeInTheDocument();
  });

  it("actualizar partidas informa el resultado y recarga", async () => {
    api.sync.mockResolvedValue({ fetched: 20, discarded: 1, new_matches: 19, drift_detected: ["ADWIN"] });
    await link();
    await summary();
    await userEvent.click(screen.getByRole("button", { name: "Actualizar partidas" }));
    expect(await screen.findByRole("status")).toHaveTextContent("19 nuevas");
    expect(screen.getByRole("status")).toHaveTextContent("ADWIN");
    expect(api.analysis).toHaveBeenCalledTimes(2);
  });

  it("muestra el enfriamiento (429) sin romper la página", async () => {
    api.sync.mockRejectedValue(new ApiError("Ya se actualizó esta cuenta hace poco. Espera 90 s.", 429));
    await link();
    await summary();
    await userEvent.click(screen.getByRole("button", { name: "Actualizar partidas" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Espera 90 s");
    expect((await summary()).getByText("3.21")).toBeInTheDocument();
  });

  it("jugador sin partidas muestra el mensaje de la API", async () => {
    api.analysis.mockRejectedValue(new ApiError("Este jugador aún no tiene partidas. Sincroniza primero.", 404));
    await link();
    expect(await screen.findByRole("alert")).toHaveTextContent("Sincroniza primero");
    expect(screen.getByRole("button", { name: "Actualizar partidas" })).toBeEnabled();
  });
});
