import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ModelStatusPage from "../pages/ModelStatusPage";
import { ApiError, apiClient } from "../services/apiClient";

vi.mock("../services/apiClient", async (importOriginal) => {
  const original = await importOriginal<typeof import("../services/apiClient")>();
  return { ...original, apiClient: { modelStatus: vi.fn() } };
});

const status = {
  game: "LOL" as const, model_id: 3, algorithm: "Random Forest", patch_version: "14.20",
  accuracy: 0.712, f1_score: 0.69, auc_roc: 0.78, meets_quality_thresholds: false,
  trained_at: "2026-10-30T12:00:00", drift_status: "monitoring" as const, drift_detectors: [] as string[],
};

beforeEach(() => vi.clearAllMocks());

describe("ModelStatusPage", () => {
  it("muestra el modelo activo y el estado de drift", async () => {
    vi.mocked(apiClient.modelStatus).mockResolvedValue(status);
    render(<ModelStatusPage />);
    expect(await screen.findByText("Random Forest")).toBeInTheDocument();
    expect(screen.getByText("0.712")).toBeInTheDocument();
    expect(screen.getByText("Sin alertas")).toBeInTheDocument();
    expect(screen.getByText(/aún no alcanza los umbrales/)).toBeInTheDocument();
  });

  it("resalta el drift detectado y los detectores", async () => {
    vi.mocked(apiClient.modelStatus).mockResolvedValue({
      ...status, drift_status: "drift_detected", drift_detectors: ["ADWIN", "DDM"], meets_quality_thresholds: true,
    });
    render(<ModelStatusPage />);
    expect(await screen.findByText("Detectado")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("ADWIN, DDM");
    expect(screen.getByText(/cumple los umbrales/)).toBeInTheDocument();
  });

  it("explica cuando todavía no hay modelo", async () => {
    vi.mocked(apiClient.modelStatus).mockRejectedValue(new ApiError("Aún no hay un modelo entrenado para LOL.", 404));
    render(<ModelStatusPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("Aún no hay un modelo entrenado");
  });
});
