import { render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ModelStatusPage from "../pages/ModelStatusPage";
import { ApiError, apiClient } from "../services/apiClient";
import { history, status } from "./fixtures";

vi.mock("../services/apiClient", async (importOriginal) => {
  const original = await importOriginal<typeof import("../services/apiClient")>();
  return { ...original, apiClient: { modelStatus: vi.fn(), modelHistory: vi.fn() } };
});

const api = vi.mocked(apiClient);

beforeEach(() => {
  vi.clearAllMocks();
  api.modelStatus.mockResolvedValue(status);
  api.modelHistory.mockResolvedValue(history);
});

describe("ModelStatusPage (Figura 19)", () => {
  it("muestra el modelo activo y si cumple los umbrales", async () => {
    render(<ModelStatusPage />);
    const card = within(await screen.findByLabelText("Modelo activo"));
    expect(card.getByText("XGBoost")).toBeInTheDocument();
    expect(card.getByText("v2 (model_id = 2)")).toBeInTheDocument();
    expect(card.getByText("0.712")).toBeInTheDocument();
    expect(card.getAllByText(/no cumple/)).toHaveLength(3);
    expect(screen.getByText(/aún no alcanza los umbrales de calidad/)).toBeInTheDocument();
  });

  it("grafica la accuracy por versión con la marca del drift", async () => {
    render(<ModelStatusPage />);
    const chart = await screen.findByRole("img");
    expect(chart).toHaveAccessibleName(/v1 \(parche 14.19\) 0.78; v2 \(parche 14.20\) 0.71/);
    expect(screen.getByText("Drift (ADWIN) · parche 14.20")).toBeInTheDocument();
    expect(screen.getByText("umbral 0.75")).toBeInTheDocument();
  });

  it("calcula los indicadores de drift y la recuperación", async () => {
    render(<ModelStatusPage />);
    const kpis = within(await screen.findByLabelText("Indicadores de drift"));
    expect(kpis.getByText("1")).toBeInTheDocument();
    expect(kpis.getByText("0.80 → 0.71")).toBeInTheDocument();
    expect(kpis.getByText("89 %")).toBeInTheDocument(); // 0.712 / 0.80
    expect(kpis.getByText(/meta ≥ 80 %, cumple/)).toBeInTheDocument();
    expect(kpis.getByText("ADWIN · DDM")).toBeInTheDocument();
  });

  it("lista el historial de eventos y de versiones", async () => {
    render(<ModelStatusPage />);
    const section = within(await screen.findByLabelText("Historial de eventos de drift y versiones de modelo"));
    expect(section.getByText("#7")).toBeInTheDocument();
    expect(section.getByText("Random Forest v1")).toBeInTheDocument();
    expect(section.getByText("XGBoost v2")).toBeInTheDocument();
    expect(section.getByText("Reentrenado")).toBeInTheDocument();
    expect(section.getAllByRole("table")).toHaveLength(2);
  });

  it("resalta el drift pendiente", async () => {
    api.modelStatus.mockResolvedValue({ ...status, drift_status: "drift_detected", drift_detectors: ["DDM"] });
    render(<ModelStatusPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Concept drift detectado por DDM");
  });

  it("explica cuando todavía no hay modelo (sin 404 en pantalla)", async () => {
    api.modelStatus.mockRejectedValue(new ApiError("Aún no hay un modelo entrenado para LOL.", 404));
    api.modelHistory.mockResolvedValue({ ...history, versions: [], drift_events: [] });
    render(<ModelStatusPage />);
    expect(await screen.findByText("Aún no hay un modelo entrenado")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("muestra el error si la API está caída", async () => {
    api.modelHistory.mockRejectedValue(new ApiError("No se pudo conectar con el servidor.", 0));
    render(<ModelStatusPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("No se pudo conectar");
  });
});
