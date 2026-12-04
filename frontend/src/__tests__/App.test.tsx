import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { ApiError, apiClient } from "../services/apiClient";
import { analysis, evolution, history, matches, meta, player, status } from "./fixtures";

vi.mock("../services/apiClient", async (importOriginal) => {
  const original = await importOriginal<typeof import("../services/apiClient")>();
  const fns = [
    "meta", "listPlayers", "linkAccount", "sync", "analysis", "patches", "evolution",
    "recommendations", "matches", "modelStatus", "modelHistory",
  ];
  return { ...original, apiClient: Object.fromEntries(fns.map((f) => [f, vi.fn()])) };
});

const api = vi.mocked(apiClient);

beforeEach(() => {
  vi.clearAllMocks();
  window.localStorage.clear();
  api.meta.mockResolvedValue(meta);
  api.listPlayers.mockResolvedValue([player]);
  api.analysis.mockResolvedValue(analysis);
  api.patches.mockResolvedValue([
    { patch_id: 1, version_tag: "14.19" },
    { patch_id: 2, version_tag: "14.20" },
  ]);
  api.evolution.mockResolvedValue(evolution);
  api.recommendations.mockResolvedValue([]);
  api.matches.mockResolvedValue(matches);
  api.modelStatus.mockResolvedValue(status);
  api.modelHistory.mockResolvedValue(history);
});

describe("App", () => {
  it("muestra las insignias de parche vigente y modelo activo", async () => {
    render(<App />);
    expect(await screen.findByText("Parche vigente: 14.20")).toBeInTheDocument();
    expect(screen.getByText(/Modelo activo: XGBoost v2/)).toBeInTheDocument();
  });

  it("carga la primera cuenta vinculada y su análisis completo", async () => {
    render(<App />);
    const kpis = within(await screen.findByLabelText("Resumen"));
    expect(kpis.getByText("3.21")).toBeInTheDocument();
    expect(api.evolution).toHaveBeenCalledWith(1, 1, 2);
    expect(api.matches).toHaveBeenCalledWith(1, 10);
  });

  it("sin cuentas ni modelo muestra estados vacíos claros", async () => {
    api.listPlayers.mockResolvedValue([]);
    api.meta.mockResolvedValue({ ...meta, current_patch: null, active_model: null });
    render(<App />);
    expect(await screen.findByText("Sin modelo entrenado")).toBeInTheDocument();
    expect(screen.getByText("Parche vigente: —")).toBeInTheDocument();
    expect(screen.getByText("Aún no hay una cuenta seleccionada")).toBeInTheDocument();
  });

  it("avisa si la API está caída", async () => {
    api.meta.mockRejectedValue(new ApiError("No se pudo conectar con el servidor.", 0));
    render(<App />);
    expect(await screen.findByRole("alert")).toHaveTextContent("La API no responde");
  });

  it("marca los datos sintéticos de forma visible", async () => {
    api.meta.mockResolvedValue({ ...meta, synthetic_data: true });
    render(<App />);
    expect(await screen.findByText("Datos sintéticos de ensayo")).toBeInTheDocument();
    expect(screen.getByText(/DATOS SINTÉTICOS/)).toBeInTheDocument();
  });

  it("vincular una cuenta nueva la selecciona y recarga", async () => {
    const nueva = { player_id: 5, game: "LOL" as const, nickname: "Nueva#EUW", region: "europe" };
    api.linkAccount.mockResolvedValue(nueva);
    render(<App />);
    await screen.findByLabelText("Resumen");
    api.listPlayers.mockResolvedValue([player, { ...nueva, matches: 0, last_match_at: null }]);
    api.analysis.mockRejectedValue(new ApiError("Este jugador aún no tiene partidas.", 404));
    await userEvent.type(screen.getByPlaceholderText("Nombre#TAG"), "Nueva#EUW");
    await userEvent.click(screen.getByRole("button", { name: "Analizar" }));
    expect(api.linkAccount).toHaveBeenCalledWith("LOL", "Nueva#EUW", "europe");
    expect(await screen.findByText("Nueva#EUW aún no tiene partidas guardadas")).toBeInTheDocument();
    expect(window.localStorage.getItem("saapre.selectedPlayer")).toBe("5");
  });

  it("navega entre pestañas con clic y con flechas del teclado", async () => {
    render(<App />);
    await screen.findByLabelText("Resumen");
    await userEvent.click(screen.getByRole("tab", { name: "Estado del modelo" }));
    expect(screen.getByRole("tab", { name: "Estado del modelo" })).toHaveAttribute("aria-selected", "true");
    expect(await screen.findByLabelText("Modelo activo")).toBeInTheDocument();
    await userEvent.keyboard("{ArrowLeft}");
    expect(screen.getByRole("tab", { name: "Evolución por parche" })).toHaveAttribute("aria-selected", "true");
    expect(await screen.findByLabelText("Métricas por parche")).toBeInTheDocument();
  });

  it("en Evolución por parche cambiar el rango vuelve a consultar", async () => {
    render(<App />);
    await screen.findByLabelText("Resumen");
    await userEvent.click(screen.getByRole("tab", { name: "Evolución por parche" }));
    await userEvent.selectOptions(await screen.findByLabelText("Desde el parche"), "2");
    await waitFor(() => expect(api.evolution).toHaveBeenLastCalledWith(1, 2, 2));
  });
});
