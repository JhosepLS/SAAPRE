import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, apiClient } from "../services/apiClient";

function mockFetch(status: number, body: unknown, ok = status < 400) {
  const fn = vi.fn().mockResolvedValue({ ok, status, json: async () => body });
  vi.stubGlobal("fetch", fn);
  return fn;
}

afterEach(() => vi.unstubAllGlobals());

describe("apiClient", () => {
  it("envía el Riot ID como JSON y devuelve el jugador", async () => {
    const fetchFn = mockFetch(201, { player_id: 1, game: "LOL", nickname: "Jugador#LAN1", region: "americas" });
    const player = await apiClient.linkAccount("LOL", "Jugador#LAN1");
    expect(player.player_id).toBe(1);
    const [url, init] = fetchFn.mock.calls[0];
    expect(url).toBe("/api/v1/players");
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body)).toEqual({ game: "LOL", nickname: "Jugador#LAN1" });
  });

  it("muestra el detalle que envía la API", async () => {
    mockFetch(404, { detail: "No se encontró esa cuenta en Riot." });
    await expect(apiClient.linkAccount("LOL", "X#Y")).rejects.toMatchObject({
      message: "No se encontró esa cuenta en Riot.",
      status: 404,
    });
  });

  it("usa un mensaje genérico en errores de validación (422)", async () => {
    mockFetch(422, { detail: [{ loc: ["body"], msg: "x" }] });
    await expect(apiClient.sync(1)).rejects.toThrow("Los datos enviados no son válidos.");
  });

  it("no muestra cuerpos que no son JSON", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 500, json: async () => { throw new Error("html"); } }));
    await expect(apiClient.health()).rejects.toThrow("Error 500 al consultar el servidor.");
  });

  it("informa cuando no hay conexión", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("fail")));
    const error = await apiClient.health().catch((e) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error.message).toBe("No se pudo conectar con el servidor.");
  });

  it("arma las rutas de consulta", async () => {
    const fetchFn = mockFetch(200, []);
    await apiClient.evolution(3, 1, 2);
    await apiClient.analysis(3, "LOL");
    await apiClient.patches("LOL");
    const urls = fetchFn.mock.calls.map((c) => c[0]);
    expect(urls).toEqual([
      "/api/v1/players/3/evolution?from_patch=1&to_patch=2",
      "/api/v1/players/3/analysis?game=LOL",
      "/api/v1/patches?game=LOL",
    ]);
  });
});
