import { useState } from "react";
import { apiClient, type Player } from "../services/apiClient";

// El mismo formato que valida el backend: Nombre#TAG (nombre de 3 a 16 caracteres, etiqueta de 3 a 5).
export const RIOT_ID = /^[^#<>\u0000-\u001f]{3,16}#[A-Za-z0-9]{3,5}$/;

interface Props {
  onLinked: (player: Player) => void;
}

// CU-01 / RF-10. React escapa el contenido por defecto; no se usa dangerouslySetInnerHTML.
export default function AccountLinkForm({ onLinked }: Props) {
  const [nickname, setNickname] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    const value = nickname.trim();
    if (!RIOT_ID.test(value)) {
      setMessage("Escribe tu Riot ID completo, por ejemplo: Nombre#LAN1.");
      return;
    }
    setBusy(true);
    setMessage("");
    try {
      onLinked(await apiClient.linkAccount("LOL", value));
    } catch (error) {
      setMessage((error as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="card form-row" aria-label="Vincular cuenta">
      <label>
        Juego
        <select defaultValue="LOL" aria-label="Juego">
          <option value="LOL">League of Legends</option>
          <option value="CS2" disabled>
            Counter-Strike 2 (próximamente)
          </option>
        </select>
      </label>
      <label className="grow">
        Riot ID
        <input
          value={nickname}
          onChange={(e) => setNickname(e.target.value)}
          maxLength={21}
          required
          placeholder="Nombre#TAG"
          autoComplete="off"
        />
      </label>
      <button type="submit" disabled={busy}>
        {busy ? "Buscando…" : "Vincular"}
      </button>
      {message && (
        <p role="alert" className="error full">
          {message}
        </p>
      )}
    </form>
  );
}
