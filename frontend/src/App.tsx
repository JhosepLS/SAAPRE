import { useState } from "react";
import AnalysisPage from "./pages/AnalysisPage";
import ModelStatusPage from "./pages/ModelStatusPage";

export default function App() {
  const [view, setView] = useState<"analysis" | "model">("analysis");
  return (
    <>
      <header>
        <strong>SAAPRE</strong>
        <nav aria-label="Principal">
          <button className={view === "analysis" ? "active" : ""} onClick={() => setView("analysis")}>
            Análisis
          </button>
          <button className={view === "model" ? "active" : ""} onClick={() => setView("model")}>
            Estado del modelo
          </button>
        </nav>
      </header>
      {view === "analysis" ? <AnalysisPage /> : <ModelStatusPage />}
    </>
  );
}
