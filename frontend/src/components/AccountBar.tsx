import { useEffect, useRef, useState, type FormEvent } from "react";
import { dateTime } from "../lib/format";
import { ApiError, apiClient, type Analysis, type Player, type PlayerSummary, type Region } from "../services/apiClient";

// El mismo formato que valida el backend: Nombre#TAG (nombre de 3 a 16 caracteres, etiqueta de 3 a 5).
export const RIOT_ID = /^[^#<>\u0000-\u001f]{3,16}#[A-Za-z0-9]{3,5}$/;

export const REGIONS: { value: Region; label: string }[] = [
  { value: "americas", label: "América (LAN, LAS, NA, BR)" },
  { value: "europe", label: "Europa (EUW, EUNE, TR)" },
  { value: "asia", label: "Asia (KR, JP)" },
  { value: "sea", label: "Oceanía y SEA (OCE)" },
];

const TAG_REGION: Record<string, Region> = {
  EUW: "europe", EUW1: "europe", EUNE: "europe", EUN1: "europe", TR1: "europe",
  NA1: "americas", BR1: "americas", LA1: "americas", LA2: "americas", LAN: "americas", LAS: "americas",
  KR: "asia", KR1: "asia", JP1: "asia", OC1: "sea", OCE: "sea",
};

/** Región sugerida a partir del TAG del Riot ID (null si no se reconoce). */
export function regionFromTag(riotId: string): Region | null {
  const tag = riotId.split("#")[1]?.trim().toUpperCase();
  return (tag && TAG_REGION[tag]) || null;
}

function secondsFrom(error: ApiError): number {
  if (error.retryAfter) return error.retryAfter;
  const found = /(\d+)\s*s/.exec(error.message);
  return found ? Number(found[1]) : 60;
}

interface Props {
  players: PlayerSummary[];
  selected: PlayerSummary | null;
  analysis: Analysis | null;
  onSelect: (playerId: number) => void;
  onLinked: (player: Player) => void;
  onSynced: () => void;
}

// CU-01 (vincular cuenta, RF-10) y CU-06 a demanda (actualizar partidas, RF-01).
// React escapa el contenido por defecto; no se usa dangerouslySetInnerHTML.
export default function AccountBar({ players, selected, analysis, onSelect, onLinked, onSynced }: Props) {
  const [nickname, setNickname] = useState("");
  const [region, setRegion] = useState<Region>("americas");
  const [regionTouched, setRegionTouched] = useState(false);
  const [busy, setBusy] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [cooldown, setCooldown] = useState(0);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setCooldown(0);
    setNotice("");
    setError("");
  }, [selected?.player_id]);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = window.setTimeout(() => setCooldown((s) => s - 1), 1000);
    return () => window.clearTimeout(timer);
  }, [cooldown]);

  function changeNickname(value: string) {
    setNickname(value);
    const guess = regionFromTag(value);
    if (guess && !regionTouched) setRegion(guess);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const value = nickname.trim();
    setNotice("");
    if (!RIOT_ID.test(value)) {
      setError("Escribe tu Riot ID completo, por ejemplo: Nombre#LAN1.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const player = await apiClient.linkAccount("LOL", value, region);
      setNickname("");
      setRegionTouched(false);
      onLinked(player);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function sync() {
    if (!selected) return;
    setSyncing(true);
    setNotice("");
    setError("");
    try {
      const result = await apiClient.sync(selected.player_id);
      setNotice(
        `Se revisaron ${result.fetched} partidas: ${result.new_matches} nuevas` +
          (result.discarded ? `, ${result.discarded} descartadas (otras colas o remakes)` : "") +
          "." +
          (result.drift_detected.length ? ` Alerta de concept drift: ${result.drift_detected.join(", ")}.` : ""),
      );
      onSynced();
    } catch (e) {
      if (e instanceof ApiError && e.status === 429) {
        setCooldown(secondsFrom(e));
        setError("Esta cuenta se actualizó hace poco; Riot limita las consultas.");
      } else {
        setError((e as Error).message);
      }
    } finally {
      setSyncing(false);
    }
  }

  function linkAnother() {
    setNickname("");
    setError("");
    input.current?.focus();
  }

  return (
    <section className="panel account-bar" aria-label="Cuenta del jugador">
      <form className="account-bar" onSubmit={submit} aria-label="Vincular cuenta" style={{ flex: "1 1 auto" }}>
        <label className="field field-game">
          Juego
          <select defaultValue="LOL">
            <option value="LOL">League of Legends</option>
            <option value="CS2" disabled>
              Counter-Strike 2 (próximamente)
            </option>
          </select>
        </label>
        <label className="field field-riot">
          Riot ID
          <input
            ref={input}
            value={nickname}
            onChange={(e) => changeNickname(e.target.value)}
            maxLength={22}
            placeholder="Nombre#TAG"
            autoComplete="off"
            spellCheck={false}
          />
        </label>
        <label className="field">
          Región
          <select
            value={region}
            onChange={(e) => {
              setRegion(e.target.value as Region);
              setRegionTouched(true);
            }}
          >
            {REGIONS.map((r) => (
              <option key={r.value} value={r.value}>
                {r.label}
              </option>
            ))}
          </select>
        </label>
        <div className="account-actions">
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? "Buscando…" : "Analizar"}
          </button>
          {selected && (
            <button type="button" className="btn btn-outline" onClick={linkAnother}>
              Vincular otra cuenta
            </button>
          )}
        </div>
      </form>

      {players.length > 0 && (
        <div className="account-actions">
          <label className="field">
            Cuentas vinculadas
            <select
              value={selected?.player_id ?? ""}
              onChange={(e) => onSelect(Number(e.target.value))}
            >
              {!selected && <option value="">Elige una cuenta…</option>}
              {players.map((p) => (
                <option key={p.player_id} value={p.player_id}>
                  {p.nickname} · {p.matches} partidas
                </option>
              ))}
            </select>
          </label>
          {selected && (
            <button
              type="button"
              className="btn btn-outline"
              onClick={sync}
              disabled={syncing || cooldown > 0}
              aria-describedby={cooldown > 0 ? "cooldown-hint" : undefined}
            >
              {syncing ? "Actualizando…" : cooldown > 0 ? `Actualizar partidas (${cooldown} s)` : "Actualizar partidas"}
            </button>
          )}
        </div>
      )}

      {selected && (
        <p className="account-meta">
          {analysis
            ? `Última partida: ${dateTime(selected.last_match_at)} · ${analysis.matches_analyzed} partidas del parche ${analysis.patch_version}`
            : `${selected.nickname} · aún sin partidas analizadas`}
        </p>
      )}

      {cooldown > 0 && (
        <p id="cooldown-hint" className="visually-hidden">
          Podrás actualizar de nuevo en {cooldown} segundos.
        </p>
      )}
      {error && (
        <p role="alert" className="message error">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" className="message info">
          {notice}
        </p>
      )}
    </section>
  );
}
