import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import AccountLinkForm, { RIOT_ID } from "../components/AccountLinkForm";
import { apiClient } from "../services/apiClient";

vi.mock("../services/apiClient", async (importOriginal) => {
  const original = await importOriginal<typeof import("../services/apiClient")>();
  return { ...original, apiClient: { ...original.apiClient, linkAccount: vi.fn() } };
});

beforeEach(() => vi.clearAllMocks());

describe("formato del Riot ID", () => {
  it.each(["Jugador#LAN1", "Mi Nombre#abc", "ñandú#LAS2"])("acepta %s", (v) => expect(RIOT_ID.test(v)).toBe(true));
  it.each(["sinTag", "ab#LAN1", "Jugador#", "Jugador#TAG-LARGO", "<script>#AAA", "Jugador#LAN1#X"])(
    "rechaza %s",
    (v) => expect(RIOT_ID.test(v)).toBe(false),
  );
});

describe("AccountLinkForm", () => {
  it("no llama a la API si el Riot ID es inválido", async () => {
    render(<AccountLinkForm onLinked={vi.fn()} />);
    await userEvent.type(screen.getByPlaceholderText("Nombre#TAG"), "sinetiqueta");
    await userEvent.click(screen.getByRole("button", { name: "Vincular" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Riot ID completo");
    expect(apiClient.linkAccount).not.toHaveBeenCalled();
  });

  it("vincula y avisa al padre", async () => {
    const player = { player_id: 7, game: "LOL" as const, nickname: "Jugador#LAN1", region: "americas" };
    vi.mocked(apiClient.linkAccount).mockResolvedValue(player);
    const onLinked = vi.fn();
    render(<AccountLinkForm onLinked={onLinked} />);
    await userEvent.type(screen.getByPlaceholderText("Nombre#TAG"), " Jugador#LAN1 ");
    await userEvent.click(screen.getByRole("button", { name: "Vincular" }));
    await waitFor(() => expect(onLinked).toHaveBeenCalledWith(player));
    expect(apiClient.linkAccount).toHaveBeenCalledWith("LOL", "Jugador#LAN1");
  });

  it("muestra el error de la API", async () => {
    vi.mocked(apiClient.linkAccount).mockRejectedValue(new Error("No se encontró esa cuenta en Riot."));
    render(<AccountLinkForm onLinked={vi.fn()} />);
    await userEvent.type(screen.getByPlaceholderText("Nombre#TAG"), "Nadie#ZZZ");
    await userEvent.click(screen.getByRole("button", { name: "Vincular" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("No se encontró esa cuenta");
  });

  it("CS2 aparece deshabilitado hasta tener FACEIT", () => {
    render(<AccountLinkForm onLinked={vi.fn()} />);
    expect(screen.getByRole("option", { name: /Counter-Strike 2/ })).toBeDisabled();
  });
});
