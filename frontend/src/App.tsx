import { useCallback, useEffect, useState } from "react";
import AccountBar from "./components/AccountBar";
import Header, { type View } from "./components/Header";
import { usePlayerData } from "./hooks/usePlayerData";
import AnalysisPage from "./pages/AnalysisPage";
import EvolutionPage from "./pages/EvolutionPage";
import ModelStatusPage from "./pages/ModelStatusPage";
import { ApiError, apiClient, type Meta, type Player, type PlayerSummary } from "./services/apiClient";

const STORAGE_KEY = "saapre.selectedPlayer";

function readStored(): number | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    return raw ? Number(raw) : null;
  } catch {
    return null;
  }
}

function store(id: number) {
  try {
    window.localStorage.setItem(STORAGE_KEY, String(id));
  } catch {
    // Sin almacenamiento local (modo privado): solo se pierde la preferencia.
  }
}

export default function App() {
  const [view, setView] = useState<View>("analysis");
  const [meta, setMeta] = useState<Meta | null>(null);
  const [players, setPlayers] = useState<PlayerSummary[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(readStored);
  const [reloadKey, setReloadKey] = useState(0);
  const [apiDown, setApiDown] = useState("");

  const refresh = useCallback(async () => {
    try {
      const [m, list] = await Promise.all([apiClient.meta("LOL"), apiClient.listPlayers("LOL")]);
      setMeta(m);
      setPlayers(list);
      setApiDown("");
      setSelectedId((current) =>
        current && list.some((p) => p.player_id === current) ? current : (list[0]?.player_id ?? null),
      );
    } catch (e) {
      setApiDown(
        e instanceof ApiError && e.status === 0
          ? "La API no responde. Comprueba que el backend esté en marcha (scripts\\run.ps1) y recarga la página."
          : (e as Error).message,
      );
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh, reloadKey]);

  const selected = players.find((p) => p.player_id === selectedId) ?? null;
  const data = usePlayerData(selected, reloadKey);

  function select(id: number) {
    setSelectedId(id);
    store(id);
  }

  function linked(player: Player) {
    select(player.player_id);
    setView((v) => (v === "model" ? "analysis" : v));
    setReloadKey((k) => k + 1);
  }

  return (
    <>
      <Header view={view} onChange={setView} meta={meta} />
      <main id="panel" role="tabpanel" aria-labelledby={`tab-${view}`}>
        {apiDown && (
          <p role="alert" className="banner error">
            {apiDown}
          </p>
        )}
        {meta?.synthetic_data && (
          <p className="banner warn">
            Estás viendo DATOS SINTÉTICOS de ensayo (cuentas DEMO-SINTETICO), no partidas reales. Para la demo real
            bórralos con <code>scripts\seed_demo.py --purge</code> y recolecta con <code>scripts\collect_demo.py</code>.
          </p>
        )}
        {view !== "model" && (
          <AccountBar
            players={players}
            selected={selected}
            analysis={data.analysis}
            onSelect={select}
            onLinked={linked}
            onSynced={() => setReloadKey((k) => k + 1)}
          />
        )}
        {view === "analysis" && <AnalysisPage player={selected} data={data} meta={meta} />}
        {view === "evolution" && <EvolutionPage player={selected} data={data} />}
        {view === "model" && <ModelStatusPage reloadKey={reloadKey} />}
      </main>
    </>
  );
}
