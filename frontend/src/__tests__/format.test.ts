import { describe, expect, it } from "vitest";
import { comparePatch, dateTime, delta, pct } from "../lib/format";

describe("formatos", () => {
  it("porcentajes y diferencias con flecha", () => {
    expect(pct(0.546)).toBe("55 %");
    expect(delta(0.3)).toEqual({ text: "▲ +0.30", trend: "up" });
    expect(delta(-0.04)).toEqual({ text: "▼ \u22120.04", trend: "down" });
    expect(delta(0.001)).toEqual({ text: "= 0.00", trend: "flat" });
    expect(delta(2, 0, " pp").text).toBe("▲ +2 pp");
  });

  it("fechas: maneja vacíos e inválidos", () => {
    expect(dateTime(null)).toBe("—");
    expect(dateTime("no-es-fecha")).toBe("—");
    expect(dateTime("2026-09-27T21:05:00")).toMatch(/^\d\d\/\d\d\/2026 \d\d:\d\d$/);
  });

  it("ordena parches numéricamente", () => {
    expect(["14.19", "14.9", "15.1"].sort(comparePatch)).toEqual(["14.9", "14.19", "15.1"]);
  });
});
