// Formatos de cifras y fechas en español (es-PE). Las cifras usan punto decimal como en las maquetas.

export const pct = (v: number) => `${Math.round(v * 100)} %`;
export const fixed = (v: number, digits = 2) => v.toFixed(digits);

/** Diferencia con signo y flecha: ▲ +0.30 / ▼ −0.04 / = 0.00 */
export function delta(value: number, digits = 2, unit = ""): { text: string; trend: "up" | "down" | "flat" } {
  const rounded = Number(value.toFixed(digits));
  if (rounded === 0) return { text: `= ${(0).toFixed(digits)}${unit}`, trend: "flat" };
  const sign = rounded > 0 ? "+" : "−";
  return {
    text: `${rounded > 0 ? "▲" : "▼"} ${sign}${Math.abs(rounded).toFixed(digits)}${unit}`,
    trend: rounded > 0 ? "up" : "down",
  };
}

const two = (n: number) => String(n).padStart(2, "0");

/** «27/09/2024 21:05» (hora local). La API envía fechas UTC sin zona. */
export function dateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`);
  if (Number.isNaN(d.getTime())) return "—";
  return `${two(d.getDate())}/${two(d.getMonth() + 1)}/${d.getFullYear()} ${two(d.getHours())}:${two(d.getMinutes())}`;
}

export function shortDateTime(iso: string): string {
  const full = dateTime(iso);
  return full === "—" ? full : `${full.slice(0, 5)} ${full.slice(11)}`;
}

/** Orden numérico de parches: «14.9» < «14.19». */
export function comparePatch(a: string, b: string): number {
  const pa = a.split(".").map(Number);
  const pb = b.split(".").map(Number);
  for (let i = 0; i < Math.max(pa.length, pb.length); i++) {
    const diff = (pa[i] ?? 0) - (pb[i] ?? 0);
    if (diff !== 0) return diff;
  }
  return 0;
}
