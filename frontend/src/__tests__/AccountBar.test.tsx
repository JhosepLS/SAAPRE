import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import AccountBar, { RIOT_ID, regionFromTag } from "../components/AccountBar";
import { ApiError, apiClient } from "../services/apiClient";
import { analysis, player } from "./fixtures";

vi.mock("../services/apiClient", async (importOriginal) => {
  const original = await importOriginal<typeof import("../services/apiClient")>();
  return { ...original, apiClient: { linkAccount: vi.fn(), sync: vi.fn() } };
});

const api = vi.mocked(apiClient);

function renderBar(overrides: Partial<Parameters<typeof AccountBar>[0]> = {}) {
  const props = {
    players: [player],
    selected: player,
    analysis,
    onSelect: vi.fn(),
    onLinked: vi.fn(),
    onSynced: vi.fn(),
    ...overrides,
  };
  render(<AccountBar {...props} />);
  return props;
}

beforeEach(() => vi.clearAllMocks());
afterEach(() => vi.useRealTimers());

describe("formato del Riot ID y región", () => {
  it.each(["Jugador#LAN1", "Mi Nombre#abc", "ñandú#LAS2", "HardLock#1217"])("acepta %s", (v) =>
    expect(RIOT_ID.test(v)).toBe(true),
  );
  it.each(["sinTag", "ab#LAN1", "Jugador#", "Jugador#TAG-LARGO", "<script>#AAA", "Jugador#LAN1#X"])(
    "rechaza %s",
    (v) => expect(RIOT_ID.test(v)).toBe(false),
  );
  it("infiere la región del TAG", () => {
    expect(regionFromTag("Agurin#EUW")).toBe("europe");
    expect(regionFromTag("x#kr")).toBe("asia");
    expect(regionFromTag("x#OCE")).toBe("sea");
    expect(regionFromTag("x#1217")).toBeNull();
  });
});

describe("AccountBar", () => {
  it("no llama a la API si el Riot ID es inválido", async () => {
    renderBar();
    await userEvent.type(screen.getByPlaceholderText("Nombre#TAG"), "sinetiqueta");
    await userEvent.click(screen.getByRole("button", { name: "Analizar" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Riot ID completo");
    expect(api.linkAccount).not.toHaveBeenCalled();
  });

  it("vincula con la región elegida (americas por defecto) y avisa al padre", async () => {
    api.linkAccount.mockResolvedValue(player);
    const props = renderBar({ selected: null, players: [] });
    expect(screen.getByLabelText("Región")).toHaveValue("americas");
    await userEvent.type(screen.getByPlaceholderText("Nombre#TAG"), " Jugador#LAN1 ");
    await userEvent.click(screen.getByRole("button", { name: "Analizar" }));
    await waitFor(() => expect(props.onLinked).toHaveBeenCalledWith(player));
    expect(api.linkAccount).toHaveBeenCalledWith("LOL", "Jugador#LAN1", "americas");
  });

  it("sugiere la región según el TAG, salvo que el usuario la cambie", async () => {
    api.linkAccount.mockResolvedValue(player);
    renderBar();
    await userEvent.type(screen.getByPlaceholderText("Nombre#TAG"), "Agurin#EUW");
    expect(screen.getByLabelText("Región")).toHaveValue("europe");
    await userEvent.selectOptions(screen.getByLabelText("Región"), "sea");
    await userEvent.type(screen.getByPlaceholderText("Nombre#TAG"), "1");
    expect(screen.getByLabelText("Región")).toHaveValue("sea");
  });

  it("muestra el error de la API (clave vencida → avisa al administrador)", async () => {
    api.linkAccount.mockRejectedValue(
      new ApiError("Riot rechazó la solicitud del servidor. Avisa al administrador.", 502),
    );
    renderBar();
    await userEvent.type(screen.getByPlaceholderText("Nombre#TAG"), "Nadie#ZZZ");
    await userEvent.click(screen.getByRole("button", { name: "Analizar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Avisa al administrador");
  });

  it("CS2 aparece deshabilitado como próximamente", () => {
    renderBar();
    expect(screen.getByRole("option", { name: /Counter-Strike 2 \(próximamente\)/ })).toBeDisabled();
  });

  it("lista las cuentas vinculadas y permite cambiar", async () => {
    const other = { ...player, player_id: 2, nickname: "Otra#EUW", matches: 7 };
    const props = renderBar({ players: [player, other] });
    await userEvent.selectOptions(screen.getByLabelText("Cuentas vinculadas"), "2");
    expect(props.onSelect).toHaveBeenCalledWith(2);
    expect(screen.getByText(/40 partidas del parche 14.20/)).toBeInTheDocument();
  });

  it("actualizar partidas informa el resultado y pide recargar", async () => {
    api.sync.mockResolvedValue({ fetched: 20, discarded: 1, new_matches: 19, drift_detected: ["ADWIN"] });
    const props = renderBar();
    await userEvent.click(screen.getByRole("button", { name: "Actualizar partidas" }));
    expect(await screen.findByRole("status")).toHaveTextContent("19 nuevas");
    expect(screen.getByRole("status")).toHaveTextContent("ADWIN");
    expect(props.onSynced).toHaveBeenCalledOnce();
  });

  it("con 429 muestra una cuenta regresiva y bloquea el botón", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    api.sync.mockRejectedValue(new ApiError("Ya se actualizó esta cuenta hace poco. Espera 3 s.", 429, 3));
    renderBar();
    fireEvent.click(screen.getByRole("button", { name: "Actualizar partidas" }));
    const button = await screen.findByRole("button", { name: "Actualizar partidas (3 s)" });
    expect(button).toBeDisabled();
    expect(screen.getByRole("alert")).toHaveTextContent("se actualizó hace poco");
    for (let i = 0; i < 3; i++) {
      await act(async () => {
        vi.advanceTimersByTime(1000);
      });
    }
    expect(screen.getByRole("button", { name: "Actualizar partidas" })).toBeEnabled();
  });
});
